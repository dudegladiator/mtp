"""Single-bond BEGV Model B approximation with exact logistic quote extraction."""

import math
from dataclasses import dataclass

import numpy as np
from scipy.integrate import solve_ivp

from mtp.accounting import inventory_change, project_inventory
from mtp.events import MarketConfig
from mtp.inventory_control import ControlConfig, _units


@dataclass(frozen=True)
class QuadraticSolution:
    market: MarketConfig
    config: ControlConfig
    times: np.ndarray
    coefficients: np.ndarray

    def __post_init__(self):
        for name in ("times", "coefficients"):
            array = np.asarray(getattr(self, name), dtype=float)
            object.__setattr__(
                self, name, np.frombuffer(array.tobytes(), dtype=float).reshape(array.shape)
            )

    def coefficients_at(self, time: float) -> tuple[float, float, float]:
        if not math.isfinite(time) or not 0 <= time <= self.market.horizon:
            raise ValueError("time must be within the solution horizon")
        return tuple(float(np.interp(time, self.times, column)) for column in self.coefficients.T)

    def value_at(self, time: float, inventory):
        """Evaluate theta = -A*q^2 - B*q - C, including off-lattice plotting points."""
        q = np.asarray(inventory, dtype=float)
        if not np.all(np.isfinite(q)):
            raise ValueError("inventory must be finite")
        a, b, c = self.coefficients_at(time)
        return -a * q**2 - b * q - c

    def quote(self, time: float, inventory: float, side: str, size: float, flow: str) -> float:
        bucket = next((b for b in self.market.sizes if b.size == size), None)
        category = next((f for f in self.market.flows if f.name == flow), None)
        if bucket is None or category is None:
            raise ValueError("request size or flow is absent from the control model")
        _units(inventory, self.config.inventory_step, "inventory")
        after = project_inventory(inventory, inventory_change(side, size))
        if max(abs(inventory), abs(after)) > self.config.inventory_limit:
            raise ValueError("inventory exceeds the solution limit")
        sign = 1 if side == "bid" else -1
        a, b, _ = self.coefficients_at(time)
        slope = category.cost_per_unit + a * (2 * sign * inventory + size) + sign * b
        return bucket.fill_model.optimal_offset(slope)


def solve_quadratic(
    market: MarketConfig, config: ControlConfig, *, rtol: float = 1e-10, atol: float = 1e-12
) -> QuadraticSolution:
    """Integrate the three coefficient equations; hard limits apply at quote time.

    The value approximation discards boundary indicators and expands H(c+p) at p=0.
    The source's zero terminal condition is required, not fitted to an absolute charge.
    """
    if config.terminal_cost_per_unit != 0:
        raise ValueError("quadratic control requires zero terminal cost")
    if not all(math.isfinite(v) and v > 0 for v in (rtol, atol)):
        raise ValueError("coefficient tolerances must be finite and positive")
    d = e = f = g = 0.0
    for bucket in market.sizes:
        _units(bucket.size, config.inventory_step, "request size")
        for flow in market.flows:
            weight = bucket.rate_per_side * flow.probability * bucket.size
            first, second = bucket.fill_model.hamiltonian_derivatives(flow.cost_per_unit)
            d += weight * second
            e += weight * bucket.size * first
            f += weight * bucket.size**2 * second
            g += weight * bucket.fill_model.hamiltonian(flow.cost_per_unit)

    def rhs(time, coefficients):
        a, b, _ = coefficients
        return [
            0.5 * config.risk_aversion * market.volatility**2 - 4 * d * a**2,
            -market.drift - 4 * d * a * b,
            -(2 * g + 2 * e * a + f * a**2 + d * b**2),
        ]

    times = np.linspace(0, market.horizon, config.time_steps + 1)
    solution = solve_ivp(
        rhs,
        (0, market.horizon),
        np.zeros(3),
        method="DOP853",
        t_eval=times,
        rtol=rtol,
        atol=atol,
    )
    if not solution.success or not np.all(np.isfinite(solution.y)):
        raise ValueError("quadratic coefficient integration failed: " + solution.message)
    return QuadraticSolution(market, config, times, solution.y.T[::-1])
