"""Independent forward inventory law for the built-in price-independent RFQ policies."""

from dataclasses import dataclass
from fractions import Fraction

import numpy as np
from scipy.integrate import solve_ivp

from mtp.events import MarketConfig
from mtp.hit_ratio import HitRatioTarget, opportunity_volume, quote_marks
from mtp.inventory_control import ControlConfig
from mtp.policies import FixedSpread, HitRatioPolicy, InventoryPolicy, QuadraticPolicy, static_quote
from mtp.service_evaluation import service_target_for
from mtp.simulation import DealerConfig

_REWARDS = (
    "spread_revenue",
    "flow_cost",
    "price_pnl",
    "inventory_exposure",
    "fills",
    "filled_volume",
    "inventory_blocked",
)


@dataclass(frozen=True)
class ForwardResult:
    market: MarketConfig
    dealer: DealerConfig
    risk_aversion: float
    times: np.ndarray
    inventories: np.ndarray
    probabilities: np.ndarray
    totals: tuple[float, ...]
    service_target: HitRatioTarget | None = None
    service_penalty: float = 0

    def __post_init__(self):
        for name in ("times", "inventories", "probabilities"):
            array = np.asarray(getattr(self, name), dtype=float)
            object.__setattr__(
                self, name, np.frombuffer(array.tobytes(), dtype=float).reshape(array.shape)
            )

    def summary(self) -> dict:
        metrics = dict(zip(_REWARDS, self.totals))
        terminal_cost = self.dealer.terminal_cost_per_unit * float(
            self.probabilities[-1] @ abs(self.inventories)
        )
        risk_cost = (
            0.5 * self.risk_aversion * self.market.volatility**2 * metrics["inventory_exposure"]
        )
        pnl = (
            metrics["spread_revenue"] - metrics["flow_cost"] + metrics["price_pnl"] - terminal_cost
        )
        requested = (
            2 * self.market.horizon * sum(b.size * b.rate_per_side for b in self.market.sizes)
        )
        summary = metrics | dict(
            pnl=pnl,
            objective=pnl - risk_cost,
            terminal_cost=terminal_cost,
            inventory_risk_cost=risk_cost,
            final_inventory=float(self.probabilities[-1] @ self.inventories),
            opportunities=self.market.total_rate * self.market.horizon,
            requested_volume=requested,
            ratio_of_expected_volumes=metrics["filled_volume"] / requested if requested else None,
            max_mass_error=float(np.max(abs(self.probabilities.sum(axis=1) - 1))),
            minimum_probability=float(self.probabilities.min()),
        )
        if self.service_target is not None:
            summary.update(
                service_target=self.service_target.level,
                service_strength=self.service_target.strength,
                service_penalty=self.service_penalty,
                time_average_instantaneous_service=metrics["filled_volume"] / requested,
            )
            summary["objective"] -= self.service_penalty
        return summary


def evaluate_policy(
    market: MarketConfig,
    policy,
    dealer: DealerConfig,
    *,
    risk_aversion: float = 0,
    inventory_step: float = 1,
    time_steps: int = 120,
    rtol: float = 1e-8,
    atol: float = 1e-10,
    service_target: HitRatioTarget | None = None,
) -> ForwardResult:
    """Integrate probability and reward rates, including blocked RFQ opportunities.

    Cash/price-dependent callables cannot be reduced to this inventory-only law.
    DOP853 tolerances and max step control numerical error, independently of the HJB.
    """
    config = ControlConfig(
        dealer.inventory_limit,
        inventory_step,
        risk_aversion,
        time_steps,
        dealer.terminal_cost_per_unit,
    )
    if not np.isfinite(rtol) or not np.isfinite(atol) or min(rtol, atol) <= 0:
        raise ValueError("forward tolerances must be finite and positive")
    if not (
        type(policy) in (FixedSpread, InventoryPolicy, QuadraticPolicy, HitRatioPolicy)
        or policy is static_quote
    ):
        raise ValueError("unsupported policy: use a built-in price-independent policy")
    if isinstance(policy, (InventoryPolicy, QuadraticPolicy, HitRatioPolicy)) and (
        policy.solution.market != market
        or policy.solution.config.inventory_limit != dealer.inventory_limit
        or policy.solution.config.inventory_step != inventory_step
        or policy.solution.config.terminal_cost_per_unit != dealer.terminal_cost_per_unit
    ):
        raise ValueError("policy configuration differs from the forward model")
    service_target = service_target_for(policy, service_target)
    volume = opportunity_volume(market) if service_target is not None else None
    mark_indices = {(side, b.size, f.name): i for i, (side, b, f) in enumerate(quote_marks(market))}

    def units(value):
        ratio = Fraction(str(value)) / Fraction(str(inventory_step))
        if ratio.denominator != 1:
            raise ValueError("inventory and sizes must align with the inventory step")
        return ratio.numerator

    half = units(config.inventory_limit)
    inventories = np.array(
        [float(i * Fraction(str(inventory_step))) for i in range(-half, half + 1)]
    )
    count = len(inventories)
    jumps = [units(b.size) for b in market.sizes]
    initial = np.zeros(count + len(_REWARDS) + (service_target is not None))
    initial[units(dealer.initial_inventory) + half] = 1

    def rhs(time, state):
        probabilities = state[:count]
        derivative = np.zeros_like(state)
        rewards = derivative[count:]
        rewards[2] = market.drift * (probabilities @ inventories)
        rewards[3] = probabilities @ inventories**2
        service_rates = np.zeros(count) if service_target is not None else None
        controls = (
            policy.solution.controls_at(time, inventories)
            if isinstance(policy, HitRatioPolicy)
            else None
        )
        theta = None
        if isinstance(policy, InventoryPolicy):
            solution = policy.solution
            i = min(
                max(int(np.searchsorted(solution.times, time, side="right")) - 1, 0),
                len(solution.times) - 2,
            )
            weight = (time - solution.times[i]) / (solution.times[i + 1] - solution.times[i])
            theta = (1 - weight) * solution.values[i] + weight * solution.values[i + 1]
        elif isinstance(policy, QuadraticPolicy):
            a, b, _ = policy.solution.coefficients_at(time)
        for bucket, jump in zip(market.sizes, jumps):
            if bucket.rate_per_side == 0:
                continue
            for sign in (1, -1):
                source = np.arange(max(0, -sign * jump), min(count, count - sign * jump))
                target = source + sign * jump
                rewards[6] += bucket.rate_per_side * (
                    probabilities.sum() - probabilities[source].sum()
                )
                if not len(source):
                    continue
                for flow in market.flows:
                    if isinstance(policy, HitRatioPolicy):
                        side = "bid" if sign == 1 else "ask"
                        offsets = controls.offsets[
                            source, mark_indices[(side, bucket.size, flow.name)]
                        ]
                    elif isinstance(policy, FixedSpread):
                        offsets = np.full(len(source), policy.offset)
                    elif isinstance(policy, QuadraticPolicy):
                        # Cancel C algebraically, before rounding full value totals.
                        slopes = (
                            flow.cost_per_unit
                            + a * (2 * sign * inventories[source] + bucket.size)
                            + sign * b
                        )
                        offsets = bucket.fill_model.optimal_offset(slopes)
                    elif theta is None:
                        offsets = np.full(len(source), bucket.fill_model.optimal_offset())
                    else:
                        slopes = flow.cost_per_unit + (theta[source] - theta[target]) / bucket.size
                        offsets = bucket.fill_model.optimal_offset(slopes)
                    fill_probability = bucket.fill_model.fill_probability(offsets)
                    flux = (
                        probabilities[source]
                        * bucket.rate_per_side
                        * flow.probability
                        * fill_probability
                    )
                    derivative[source] -= flux
                    derivative[target] += flux
                    rewards[0] += bucket.size * (flux @ offsets)
                    rewards[1] += bucket.size * flow.cost_per_unit * flux.sum()
                    rewards[4] += flux.sum()
                    rewards[5] += bucket.size * flux.sum()
                    if service_target is not None:
                        service_rates[source] += (
                            bucket.size * bucket.rate_per_side * flow.probability * fill_probability
                        )
        if service_target is not None:
            service = service_rates / volume
            rewards[7] = probabilities @ (
                service_target.strength * volume / 2 * (service - service_target.level) ** 2
            )
        return derivative

    times = np.linspace(0, market.horizon, time_steps + 1)
    solution = solve_ivp(
        rhs,
        (0, market.horizon),
        initial,
        method="DOP853",
        t_eval=times,
        max_step=market.horizon / time_steps,
        rtol=rtol,
        atol=atol,
    )
    if (
        not solution.success
        or not np.all(np.isfinite(solution.y))
        or solution.y[:count].min() < -1e-9
    ):
        raise ValueError("forward integration failed: " + solution.message)
    return ForwardResult(
        market,
        dealer,
        risk_aversion,
        times,
        inventories,
        solution.y[:count].T,
        tuple(float(value) for value in solution.y[count : count + len(_REWARDS), -1]),
        service_target,
        float(solution.y[-1, -1]) if service_target is not None else 0,
    )
