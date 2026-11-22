"""Finite-inventory reference for the expected-wealth HJB with logistic RFQs."""

import math
from dataclasses import dataclass
from fractions import Fraction

import numpy as np
from numpy.typing import NDArray

from mtp.accounting import inventory_change, project_inventory
from mtp.events import MarketConfig


def _units(value: float, step: float, name: str) -> int:
    if not math.isfinite(value):
        raise ValueError(f"{name} must be finite")
    ratio = Fraction(str(value)) / Fraction(str(step))
    if ratio.denominator != 1:
        raise ValueError(f"{name} must align with the inventory step")
    return ratio.numerator


@dataclass(frozen=True)
class ControlConfig:
    inventory_limit: float
    inventory_step: float = 1
    risk_aversion: float = 0.1
    time_steps: int = 600
    terminal_cost_per_unit: float = 0

    def __post_init__(self):
        if not math.isfinite(self.inventory_step) or self.inventory_step <= 0:
            raise ValueError("inventory step must be finite and positive")
        for value in (self.inventory_limit, self.risk_aversion, self.terminal_cost_per_unit):
            if not math.isfinite(value) or value < 0:
                raise ValueError("control costs and inventory limit must be finite and nonnegative")
        if type(self.time_steps) is not int or self.time_steps <= 0:
            raise ValueError("time steps must be a positive integer")
        _units(self.inventory_limit, self.inventory_step, "inventory limit")


@dataclass(frozen=True)
class ControlSolution:
    market: MarketConfig
    config: ControlConfig
    times: NDArray[np.float64]
    inventories: NDArray[np.float64]
    values: NDArray[np.float64]

    def __post_init__(self):
        # An immutable byte buffer prevents aliases and re-enabling the write flag.
        for name in ("times", "inventories", "values"):
            array = np.asarray(getattr(self, name), dtype=float)
            frozen = np.frombuffer(array.tobytes(), dtype=float).reshape(array.shape)
            object.__setattr__(self, name, frozen)

    def value_at(self, time: float, inventory: float) -> float:
        if not math.isfinite(time) or not 0 <= time <= self.market.horizon:
            raise ValueError("time must be within the solution horizon")
        if abs(inventory) > self.config.inventory_limit:
            raise ValueError("inventory exceeds the solution limit")
        index = (
            _units(inventory, self.config.inventory_step, "inventory") + len(self.inventories) // 2
        )
        return float(np.interp(time, self.times, self.values[:, index]))

    def quote(self, time: float, inventory: float, side: str, size: float, flow: str) -> float:
        bucket = next((b for b in self.market.sizes if b.size == size), None)
        category = next((f for f in self.market.flows if f.name == flow), None)
        if bucket is None or category is None:
            raise ValueError("request size or flow is absent from the control model")
        after = project_inventory(inventory, inventory_change(side, size))
        slope = (
            category.cost_per_unit
            + (self.value_at(time, inventory) - self.value_at(time, after)) / size
        )
        return bucket.fill_model.optimal_offset(slope)


@np.errstate(over="ignore", invalid="ignore")
def solve_inventory(market: MarketConfig, config: ControlConfig) -> ControlSolution:
    """Integrate backward from terminal cost using a monotone explicit Euler step.

    dt * total RFQ rate <= 1 bounds all possible controlled transition rates.
    Jumps outside the hard inventory cap contribute no Hamiltonian term.
    """
    dt = market.horizon / config.time_steps
    if dt * market.total_rate > 1:
        raise ValueError("time step must satisfy dt * total_rate <= 1")
    jumps = [_units(b.size, config.inventory_step, "request size") for b in market.sizes]
    half = _units(config.inventory_limit, config.inventory_step, "inventory limit")
    inventories = np.array(
        [float(i * Fraction(str(config.inventory_step))) for i in range(-half, half + 1)]
    )
    times = np.linspace(0, market.horizon, config.time_steps + 1)
    values = np.empty((len(times), len(inventories)))
    values[-1] = -config.terminal_cost_per_unit * abs(inventories)
    running = (
        market.drift * inventories
        - 0.5 * config.risk_aversion * market.volatility**2 * inventories**2
    )
    for index in range(config.time_steps - 1, -1, -1):
        current = values[index + 1]
        derivative = running.copy()
        for bucket, jump in zip(market.sizes, jumps):
            if bucket.rate_per_side == 0 or jump >= len(inventories):
                continue
            bid = (current[:-jump] - current[jump:]) / bucket.size
            for flow in market.flows:
                if flow.probability == 0:
                    continue
                rate_size = bucket.rate_per_side * flow.probability * bucket.size
                derivative[:-jump] += rate_size * bucket.fill_model.hamiltonian(
                    flow.cost_per_unit + bid
                )
                derivative[jump:] += rate_size * bucket.fill_model.hamiltonian(
                    flow.cost_per_unit - bid
                )
        values[index] = current + dt * derivative
    if not np.all(np.isfinite(values)):
        raise ValueError("control values are outside the representable float range")
    return ControlSolution(market, config, times, inventories, values)
