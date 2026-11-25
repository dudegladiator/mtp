"""Finite-inventory hit-ratio control and the BC2026 quadratic value approximation."""

from dataclasses import dataclass
from fractions import Fraction

import numpy as np
from scipy.integrate import solve_ivp

from mtp.accounting import inventory_change, project_inventory
from mtp.hit_ratio import (
    HitRatioTarget,
    QualityTarget,
    opportunity_volume,
    quote_marks,
    solve_hit_ratio,
)
from mtp.inventory_control import ControlSolution, _units, solve_inventory
from mtp.quadratic_control import QuadraticSolution, solve_quadratic


def inventory_menu(solution, time, inventory):
    """Return per-unit continuation/cost slopes and admissibility for broadcast t/q."""
    t, q = np.broadcast_arrays(np.asarray(time, dtype=float), np.asarray(inventory, dtype=float))
    if not np.all(np.isfinite(t)) or np.any((t < 0) | (t > solution.market.horizon)):
        raise ValueError("time must be within the solution horizon")
    if not np.all(np.isfinite(q)) or np.any(abs(q) > solution.config.inventory_limit):
        raise ValueError("inventory must be finite and within the solution limit")
    unique, inverse = np.unique(q, return_inverse=True)
    units = np.array(
        [_units(float(x), solution.config.inventory_step, "inventory") for x in unique]
    )[inverse].reshape(q.shape)
    half = _units(
        solution.config.inventory_limit, solution.config.inventory_step, "inventory limit"
    )
    marks = quote_marks(solution.market)
    slopes = np.empty(t.shape + (len(marks),))
    active = np.empty(slopes.shape, dtype=bool)
    if isinstance(solution, ControlSolution):
        index = np.clip(
            np.searchsorted(solution.times, t, side="right") - 1, 0, len(solution.times) - 2
        )
        weight = (t - solution.times[index]) / (solution.times[index + 1] - solution.times[index])

        def values(position):
            return (1 - weight) * solution.values[index, position] + weight * solution.values[
                index + 1, position
            ]

        current = values(units + half)
    else:
        a = np.interp(t, solution.times, solution.coefficients[:, 0])
        b = np.interp(t, solution.times, solution.coefficients[:, 1])
    for j, (side, bucket, flow) in enumerate(marks):
        sign = 1 if side == "bid" else -1
        after = units + sign * _units(bucket.size, solution.config.inventory_step, "request size")
        active[..., j] = abs(after) <= half
        if isinstance(solution, ControlSolution):
            difference = (current - values(np.clip(after + half, 0, 2 * half))) / bucket.size
        else:
            difference = a * (2 * sign * q + bucket.size) + sign * b
        slopes[..., j] = flow.cost_per_unit + difference
    return slopes, active


def _controls(solution, time, inventory):
    slopes, active = inventory_menu(solution, time, inventory)
    return solve_hit_ratio(solution.market, slopes, solution.target, admissible=active)


def _quote(solution, time, inventory, side, size, flow):
    after = project_inventory(inventory, inventory_change(side, size))
    if max(abs(inventory), abs(after)) > solution.config.inventory_limit:
        raise ValueError("inventory exceeds the solution limit")
    marks = quote_marks(solution.market)
    index = next(
        (j for j, (s, b, f) in enumerate(marks) if s == side and b.size == size and f.name == flow),
        None,
    )
    if index is None:
        raise ValueError("request size or flow is absent from the control model")
    return float(_controls(solution, time, inventory).offsets[index])


@dataclass(frozen=True)
class HitRatioSolution(ControlSolution):
    target: HitRatioTarget
    max_dual_residual: float

    def controls_at(self, time, inventory):
        return _controls(self, time, inventory)

    def quote(self, time, inventory, side, size, flow):
        return _quote(self, time, inventory, side, size, flow)


@dataclass(frozen=True)
class HitRatioQuadraticSolution(QuadraticSolution):
    target: HitRatioTarget
    closure_dual: np.ndarray

    def __post_init__(self):
        super().__post_init__()
        object.__setattr__(
            self,
            "closure_dual",
            np.frombuffer(np.asarray(self.closure_dual, dtype=float).tobytes(), dtype=float),
        )

    def controls_at(self, time, inventory):
        return _controls(self, time, inventory)

    def quote(self, time, inventory, side, size, flow):
        return _quote(self, time, inventory, side, size, flow)


def solve_service_control(market, config, target):
    opportunity_volume(market, target)
    if target.strength == 0:
        base = solve_inventory(market, config)
        return HitRatioSolution(
            market, config, base.times, base.inventories, base.values, target, 0.0
        )
    dt = market.horizon / config.time_steps
    if dt * market.total_rate > 1:
        raise ValueError("time step must satisfy dt * total_rate <= 1")
    half = _units(config.inventory_limit, config.inventory_step, "inventory limit")
    indices = np.arange(-half, half + 1)
    inventories = np.array([float(i * Fraction(str(config.inventory_step))) for i in indices])
    marks = quote_marks(market)
    jumps = np.array(
        [
            (1 if side == "bid" else -1) * _units(b.size, config.inventory_step, "request size")
            for side, b, _ in marks
        ]
    )
    after = indices[:, None] + jumps
    active = abs(after) <= half
    after = np.clip(after + half, 0, 2 * half)
    sizes = np.array([b.size for _, b, _ in marks])
    costs = np.array([f.cost_per_unit for _, _, f in marks])
    values = np.empty((config.time_steps + 1, len(indices)))
    values[-1] = -config.terminal_cost_per_unit * abs(inventories)
    running = (
        market.drift * inventories
        - config.risk_aversion / 2 * market.volatility**2 * inventories**2
    )
    residual = 0.0
    for i in range(config.time_steps - 1, -1, -1):
        current = values[i + 1]
        slopes = costs + (current[:, None] - current[after]) / sizes
        control = solve_hit_ratio(market, slopes, target, admissible=active)
        values[i] = current + dt * (running + control.hamiltonian)
        residual = max(residual, float(np.max(abs(control.residual))))
    if not np.all(np.isfinite(values)):
        raise ValueError("service control values are not finite")
    return HitRatioSolution(
        market,
        config,
        np.linspace(0, market.horizon, config.time_steps + 1),
        inventories,
        values,
        target,
        residual,
    )


def solve_service_quadratic(market, config, target):
    if isinstance(target, QualityTarget):
        raise ValueError("quality targets require the numerical service solver")
    W = opportunity_volume(market)
    if target.strength == 0:
        base = solve_quadratic(market, config)
        return HitRatioQuadraticSolution(
            market, config, base.times, base.coefficients, target, np.zeros(len(base.times))
        )
    if config.terminal_cost_per_unit:
        raise ValueError("quadratic service control requires zero terminal cost")
    d = e = f = g = first_moment = second_size_moment = 0.0
    for bucket in market.sizes:
        _units(bucket.size, config.inventory_step, "request size")
        for flow in market.flows:
            weight = bucket.rate_per_side * flow.probability * bucket.size
            first, second = bucket.fill_model.hamiltonian_derivatives(flow.cost_per_unit)
            d += weight * second
            e += weight * bucket.size * first
            f += weight * bucket.size**2 * second
            g += weight * bucket.fill_model.hamiltonian(flow.cost_per_unit)
            first_moment += weight * first
            second_size_moment += weight * bucket.size * second
    kappa = target.strength

    def closure(a):
        return (
            kappa
            / (1 + 2 * kappa * d / W)
            * (target.level + 2 * (first_moment + second_size_moment * a) / W)
        )

    def rhs(time, coefficients):
        a, b, _ = coefficients
        dual = closure(a)
        return [
            config.risk_aversion / 2 * market.volatility**2 - 4 * d * a * a,
            -market.drift - 4 * d * a * b,
            -(2 * g + 2 * e * a + f * a * a + d * b * b) + (d + W / (2 * kappa)) * dual**2,
        ]

    times = np.linspace(0, market.horizon, config.time_steps + 1)
    result = solve_ivp(
        rhs, (0, market.horizon), np.zeros(3), t_eval=times, method="DOP853", rtol=1e-10, atol=1e-12
    )
    if not result.success or not np.all(np.isfinite(result.y)):
        raise ValueError("quadratic service integration failed: " + result.message)
    coefficients = result.y.T[::-1]
    return HitRatioQuadraticSolution(
        market, config, times, coefficients, target, closure(coefficients[:, 0])
    )
