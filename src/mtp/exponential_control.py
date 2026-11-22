"""G2017 Model B benchmark with execution intensities, in original source units."""

import math
from dataclasses import dataclass
from fractions import Fraction

import numpy as np
from scipy.integrate import solve_ivp


@dataclass(frozen=True)
class ExponentialConfig:
    arrival_scale: float
    decay: float
    size: float
    inventory_limit: float
    volatility: float
    risk_aversion: float
    horizon: float
    terminal_cost_per_unit: float = 0

    def __post_init__(self):
        for name, value in vars(self).items():
            if not math.isfinite(value) or value < 0:
                raise ValueError(f"{name} must be finite and nonnegative")
        if min(self.decay, self.size, self.horizon) <= 0:
            raise ValueError("decay, size, and horizon must be positive")
        if (Fraction(str(self.inventory_limit)) / Fraction(str(self.size))).denominator != 1:
            raise ValueError("inventory limit must align with request size")

    def optimal_offset(self, slope):
        return np.asarray(slope) + 1 / self.decay

    def hamiltonian(self, slope):
        if self.arrival_scale == 0:
            return np.zeros_like(np.asarray(slope), dtype=float)
        with np.errstate(over="ignore", invalid="ignore"):
            values = self.arrival_scale / self.decay * np.exp(-1 - self.decay * np.asarray(slope))
        if not np.all(np.isfinite(values)):
            raise ValueError("exponential Hamiltonian is outside the representable range")
        return values


@dataclass(frozen=True)
class ExponentialSolution:
    config: ExponentialConfig
    times: np.ndarray
    inventories: np.ndarray
    values: np.ndarray
    bid_offsets: np.ndarray
    ask_offsets: np.ndarray

    def __post_init__(self):
        for name in ("times", "inventories", "values", "bid_offsets", "ask_offsets"):
            array = np.asarray(getattr(self, name), dtype=float)
            object.__setattr__(
                self, name, np.frombuffer(array.tobytes(), dtype=float).reshape(array.shape)
            )


def solve_exponential(
    config: ExponentialConfig, *, time_steps: int = 120, rtol: float = 1e-8, atol: float = 1e-7
) -> ExponentialSolution:
    """Solve the nine-state source example with adaptive implicit Radau integration."""
    if type(time_steps) is not int or time_steps <= 0:
        raise ValueError("time steps must be a positive integer")
    if not all(math.isfinite(v) and v > 0 for v in (rtol, atol)):
        raise ValueError("tolerances must be finite and positive")
    half = int(Fraction(str(config.inventory_limit)) / Fraction(str(config.size)))
    inventories = np.arange(-half, half + 1, dtype=float) * config.size
    running = -0.5 * config.risk_aversion * config.volatility**2 * inventories**2

    def rhs(time, theta):
        derivative = running.copy()
        slope = (theta[:-1] - theta[1:]) / config.size
        derivative[:-1] += config.size * config.hamiltonian(slope)
        derivative[1:] += config.size * config.hamiltonian(-slope)
        return derivative

    elapsed = np.linspace(0, config.horizon, time_steps + 1)
    solution = solve_ivp(
        rhs,
        (0, config.horizon),
        -config.terminal_cost_per_unit * abs(inventories),
        method="Radau",
        t_eval=elapsed,
        max_step=config.horizon / time_steps,
        rtol=rtol,
        atol=atol,
    )
    if not solution.success or not np.all(np.isfinite(solution.y)):
        raise ValueError("exponential control integration failed: " + solution.message)
    values = solution.y.T[::-1]
    bid, ask = np.full_like(values, np.nan), np.full_like(values, np.nan)
    slopes = (values[:, :-1] - values[:, 1:]) / config.size
    bid[:, :-1] = config.optimal_offset(slopes)
    ask[:, 1:] = config.optimal_offset(-slopes)
    return ExponentialSolution(config, elapsed, inventories, values, bid, ask)
