"""Monotone implicit Euler reference with sparse Newton solves for two assets."""

import math
from dataclasses import dataclass

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.linalg import spsolve

from mtp.two_asset import (
    TwoAssetConfig,
    TwoAssetMarket,
    checked_inventory,
    checked_request,
    checked_time,
    frozen_array,
    inventory_grid,
    transitions,
)


@dataclass(frozen=True)
class TwoAssetSolution:
    market: TwoAssetMarket
    config: TwoAssetConfig
    times: np.ndarray
    inventories: tuple[np.ndarray, np.ndarray]
    values: np.ndarray
    max_scaled_residual: float
    max_iterations_used: int

    def __post_init__(self):
        for name in ("times", "values"):
            object.__setattr__(self, name, frozen_array(getattr(self, name)))
        object.__setattr__(self, "inventories", tuple(frozen_array(q) for q in self.inventories))

    def value_at(self, time, inventory):
        checked_time(self.market, time)
        _, index = checked_inventory(self.config, inventory)
        return float(np.interp(time, self.times, self.values[(slice(None), *index)]))

    def quote(self, time, inventory, asset, side, size, flow):
        q, after, bucket, category, _ = checked_request(
            self.market, self.config, inventory, asset, side, size, flow
        )
        slope = (
            category.cost_per_unit + (self.value_at(time, q) - self.value_at(time, after)) / size
        )
        return bucket.fill_model.optimal_offset(slope)


def solve_two_asset(market, config, *, rtol=1e-10, atol=1e-8, max_iterations=30):
    """Solve theta_u = mu.q - gamma*q.Sigma.q/2 + sum(lambda*pi*z*H).

    Zero terminal correction and rectangular hard caps match BEGV Section 6.
    Each Newton residual must satisfy atol + rtol*max(abs(new), abs(previous))
    componentwise. Backtracking requires a decrease in the fixed-scale residual.
    """
    if not all(math.isfinite(v) and v > 0 for v in (rtol, atol)):
        raise ValueError("Newton tolerances must be finite and positive")
    if type(max_iterations) is not int or max_iterations < 1:
        raise ValueError("max_iterations must be a positive integer")
    axes, q = inventory_grid(config)
    count = len(q)
    dt = market.horizon / config.time_steps
    drift = np.array([a.drift for a in market.assets])
    running = q @ drift - config.risk_aversion / 2 * np.einsum(
        "ni,ij,nj->n", q, market.covariance, q
    )
    edges = [
        edge
        for edge in transitions(market, config)
        if edge[1].rate_per_side * edge[2].probability > 0
    ]

    def operator(values, jacobian=False):
        derivative = running.copy()
        diagonal = np.ones(count)
        data, rows, columns = [], [], []
        for _, bucket, flow, _, source, target in edges:
            rate = bucket.rate_per_side * flow.probability
            slope = flow.cost_per_unit + (values[source] - values[target]) / bucket.size
            hamiltonian = bucket.fill_model.hamiltonian(slope)
            derivative[source] += rate * bucket.size * hamiltonian
            if jacobian:
                omega = bucket.fill_model.beta * hamiltonian
                weight = dt * rate * omega / (1 + omega)
                diagonal[source] += weight
                data.append(-weight)
                rows.append(source)
                columns.append(target)
        if not jacobian:
            return derivative, None
        data.append(diagonal)
        rows.append(np.arange(count))
        columns.append(np.arange(count))
        matrix = coo_matrix(
            (np.concatenate(data), (np.concatenate(rows), np.concatenate(columns))),
            shape=(count, count),
        ).tocsr()
        return derivative, matrix

    values = np.zeros((config.time_steps + 1, count))
    largest_residual = 0.0
    most_iterations = 0
    for index in range(config.time_steps - 1, -1, -1):
        previous = values[index + 1]
        current = previous.copy()
        for iteration in range(max_iterations + 1):
            derivative, jacobian = operator(current, True)
            residual = current - previous - dt * derivative
            scale = atol + rtol * np.maximum(abs(current), abs(previous))
            norm = float(np.max(abs(residual) / scale))
            if not math.isfinite(norm):
                raise ValueError("nonfinite two-asset Newton residual")
            if norm <= 1:
                largest_residual = max(largest_residual, norm)
                most_iterations = max(most_iterations, iteration)
                break
            if iteration == max_iterations:
                raise ValueError("two-asset Newton iteration did not converge")
            correction = spsolve(jacobian, -residual)
            for power in range(20):
                trial = current + correction * 0.5**power
                derivative, _ = operator(trial)
                trial_residual = trial - previous - dt * derivative
                if np.all(np.isfinite(trial)) and np.max(abs(trial_residual) / scale) < norm:
                    current = trial
                    break
            else:
                raise ValueError("two-asset Newton backtracking did not converge")
        values[index] = current
    return TwoAssetSolution(
        market,
        config,
        np.linspace(0, market.horizon, config.time_steps + 1),
        axes,
        values.reshape(-1, len(axes[0]), len(axes[1])),
        largest_residual,
        most_iterations,
    )
