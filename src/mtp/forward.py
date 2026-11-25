"""Independent forward inventory law for the built-in price-independent RFQ policies."""

from dataclasses import dataclass
from fractions import Fraction

import numpy as np
from scipy.integrate import solve_ivp
from scipy.sparse import csc_matrix
from scipy.sparse.linalg import expm_multiply

from mtp.events import MarketConfig
from mtp.hit_ratio import (
    HitRatioTarget,
    QualityTarget,
    flow_service_weights,
    opportunity_volume,
    quote_marks,
)
from mtp.inventory_control import ControlConfig
from mtp.policies import (
    FixedSpread,
    HitRatioPolicy,
    InventoryPolicy,
    QuadraticPolicy,
    StationaryPolicy,
    base_policy,
    execution_market_matches,
    static_quote,
)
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


def _stationary_law(rhs, initial, count, times):
    """Propagate the constant Markov generator and additive rewards together.

    Reward coordinates are scaled before exponentiation so currency magnitudes
    do not inflate the matrix norm. Reward columns are zero and never feed back
    into inventory probabilities.
    """
    rows, columns, data = [], [], []
    scales = np.ones(len(initial))
    basis = np.zeros_like(initial)
    for column in range(count):
        basis[column] = 1
        rates = rhs(0, basis)
        basis[column] = 0
        indices = np.flatnonzero(rates)
        rows.extend(indices)
        columns.extend([column] * len(indices))
        data.extend(rates[indices])
        scales[count:] = np.maximum(scales[count:], abs(rates[count:]))
    matrix = csc_matrix(
        (np.asarray(data) / scales[rows], (rows, columns)), shape=(len(initial), len(initial))
    )
    values = expm_multiply(
        matrix,
        initial,
        start=0,
        stop=times[-1],
        num=len(times),
        traceA=float(matrix.diagonal().sum()),
    )
    return values.T * scales[:, None]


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
    flow_totals: tuple[tuple[float, ...], ...] = ()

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
            summary["by_flow"] = {}
            for flow, totals in zip(self.market.flows, self.flow_totals):
                requested_flow = requested * flow.probability
                row = dict(zip(("fills", "filled_volume", "spread_revenue", "flow_cost"), totals))
                row.update(
                    opportunities=self.market.total_rate * self.market.horizon * flow.probability,
                    requested_volume=requested_flow,
                    size_weighted_service=row["filled_volume"] / requested_flow
                    if requested_flow
                    else None,
                )
                summary["by_flow"][flow.name] = row
            if isinstance(self.service_target, QualityTarget):
                weights = flow_service_weights(self.market, self.service_target)
                weighted_requested = requested * sum(
                    f.probability * weights[f.name] for f in self.market.flows
                )
                weighted_filled = sum(
                    weights[name] * row["filled_volume"] for name, row in summary["by_flow"].items()
                )
                summary.update(
                    service_measure="quality_adjusted",
                    service_weights=weights,
                    weighted_requested_volume=weighted_requested,
                    weighted_filled_volume=weighted_filled,
                    raw_time_average_instantaneous_service=metrics["filled_volume"] / requested,
                    time_average_instantaneous_service=weighted_filled / weighted_requested,
                )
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
    evaluation_target: HitRatioTarget | None = None,
) -> ForwardResult:
    """Integrate probability and reward rates, including blocked RFQ opportunities.

    Cash/price-dependent callables cannot be reduced to this inventory-only law.
    Time-dependent policies use DOP853 with the supplied tolerances and max step.
    Frozen policies use a constant-generator matrix exponential with scaled rewards.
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
        type(policy)
        in (FixedSpread, InventoryPolicy, QuadraticPolicy, HitRatioPolicy, StationaryPolicy)
        or policy is static_quote
    ):
        raise ValueError("unsupported policy: use a built-in price-independent policy")
    quoted = base_policy(policy)
    if isinstance(quoted, (InventoryPolicy, QuadraticPolicy, HitRatioPolicy)) and (
        not execution_market_matches(policy, market)
        or quoted.solution.config.inventory_limit != dealer.inventory_limit
        or quoted.solution.config.inventory_step != inventory_step
        or quoted.solution.config.terminal_cost_per_unit != dealer.terminal_cost_per_unit
    ):
        raise ValueError("policy configuration differs from the forward model")
    service_target = service_target_for(policy, service_target, evaluation_target=evaluation_target)
    estimated_costs = (
        {flow.name: flow.cost_per_unit for flow in quoted.solution.market.flows}
        if isinstance(quoted, (InventoryPolicy, QuadraticPolicy, HitRatioPolicy))
        else {}
    )
    volume = opportunity_volume(market, service_target) if service_target is not None else None
    quality = flow_service_weights(market, service_target)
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
    flow_offset = count + len(_REWARDS) + (service_target is not None)
    initial = np.zeros(flow_offset + (4 * len(market.flows) if service_target is not None else 0))
    initial[units(dealer.initial_inventory) + half] = 1

    frozen_controls = (
        quoted.solution.controls_at(policy.quote_time, inventories)
        if isinstance(policy, StationaryPolicy) and isinstance(quoted, HitRatioPolicy)
        else None
    )

    def rhs(time, state):
        probabilities = state[:count]
        derivative = np.zeros_like(state)
        rewards = derivative[count:]
        quote_time = policy.quote_time if isinstance(policy, StationaryPolicy) else time
        flow_rewards = derivative[flow_offset:].reshape(-1, 4)
        rewards[2] = market.drift * (probabilities @ inventories)
        rewards[3] = probabilities @ inventories**2
        service_rates = np.zeros(count) if service_target is not None else None
        controls = (
            (
                frozen_controls
                if frozen_controls is not None
                else quoted.solution.controls_at(quote_time, inventories)
            )
            if isinstance(quoted, HitRatioPolicy)
            else None
        )
        theta = None
        if isinstance(quoted, InventoryPolicy):
            solution = quoted.solution
            i = min(
                max(int(np.searchsorted(solution.times, quote_time, side="right")) - 1, 0),
                len(solution.times) - 2,
            )
            weight = (quote_time - solution.times[i]) / (solution.times[i + 1] - solution.times[i])
            theta = (1 - weight) * solution.values[i] + weight * solution.values[i + 1]
        elif isinstance(quoted, QuadraticPolicy):
            a, b, _ = quoted.solution.coefficients_at(quote_time)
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
                for flow_index, flow in enumerate(market.flows):
                    if isinstance(quoted, HitRatioPolicy):
                        side = "bid" if sign == 1 else "ask"
                        offsets = controls.offsets[
                            source, mark_indices[(side, bucket.size, flow.name)]
                        ]
                    elif isinstance(quoted, FixedSpread):
                        offsets = np.full(len(source), quoted.offset)
                    elif isinstance(quoted, QuadraticPolicy):
                        # Cancel C algebraically, before rounding full value totals.
                        slopes = (
                            estimated_costs[flow.name]
                            + a * (2 * sign * inventories[source] + bucket.size)
                            + sign * b
                        )
                        offsets = bucket.fill_model.optimal_offset(slopes)
                    elif theta is None:
                        offsets = np.full(len(source), bucket.fill_model.optimal_offset())
                    else:
                        slopes = (
                            estimated_costs[flow.name]
                            + (theta[source] - theta[target]) / bucket.size
                        )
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
                        flow_rewards[flow_index] += (
                            flux.sum(),
                            bucket.size * flux.sum(),
                            bucket.size * (flux @ offsets),
                            bucket.size * flow.cost_per_unit * flux.sum(),
                        )
                        service_rates[source] += (
                            bucket.size
                            * bucket.rate_per_side
                            * flow.probability
                            * fill_probability
                            * quality[flow.name]
                        )
        if service_target is not None:
            service = service_rates / volume
            rewards[7] = probabilities @ (
                service_target.strength * volume / 2 * (service - service_target.level) ** 2
            )
        return derivative

    times = np.linspace(0, market.horizon, time_steps + 1)
    if isinstance(policy, StationaryPolicy):
        values = _stationary_law(rhs, initial, count, times)
    else:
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
        if not solution.success:
            raise ValueError("forward integration failed: " + solution.message)
        values = solution.y
    if not np.all(np.isfinite(values)) or values[:count].min() < -1e-9:
        raise ValueError("forward integration produced nonfinite or negative probabilities")
    return ForwardResult(
        market,
        dealer,
        risk_aversion,
        times,
        inventories,
        values[:count].T,
        tuple(float(value) for value in values[count : count + len(_REWARDS), -1]),
        service_target,
        float(values[count + len(_REWARDS), -1]) if service_target is not None else 0,
        tuple(tuple(float(v) for v in row) for row in values[flow_offset:, -1].reshape(-1, 4)),
    )
