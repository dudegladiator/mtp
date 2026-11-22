"""BEGV matrix Riccati approximation with exact cost-aware logistic quote extraction."""

import math
from dataclasses import dataclass

import numpy as np
from scipy.integrate import solve_ivp

from mtp.inventory_control import _units
from mtp.two_asset import (
    TwoAssetConfig,
    TwoAssetMarket,
    checked_request,
    checked_time,
    frozen_array,
)


@dataclass(frozen=True)
class TwoAssetQuadraticSolution:
    market: TwoAssetMarket
    config: TwoAssetConfig
    times: np.ndarray
    a: np.ndarray
    b: np.ndarray
    c: np.ndarray

    def __post_init__(self):
        for name in ("times", "a", "b", "c"):
            object.__setattr__(self, name, frozen_array(getattr(self, name)))

    def coefficients_at(self, time):
        checked_time(self.market, time)
        a = np.array([np.interp(time, self.times, v) for v in self.a.reshape(-1, 4).T])
        b = np.array([np.interp(time, self.times, v) for v in self.b.T])
        return a.reshape(2, 2), b, float(np.interp(time, self.times, self.c))

    def value_at(self, time, inventory):
        q = np.asarray(inventory, dtype=float)
        if q.shape[-1:] != (2,) or not np.all(np.isfinite(q)):
            raise ValueError("inventory must have two finite components")
        a, b, c = self.coefficients_at(time)
        return -np.einsum("...i,ij,...j->...", q, a, q) - q @ b - c

    def quote(self, time, inventory, asset, side, size, flow):
        q, _, bucket, category, sign = checked_request(
            self.market, self.config, inventory, asset, side, size, flow
        )
        a, b, _ = self.coefficients_at(time)
        slope = (
            category.cost_per_unit
            + 2 * sign * (a @ q)[asset]
            + size * a[asset, asset]
            + sign * b[asset]
        )
        return bucket.fill_model.optimal_offset(slope)


def solve_two_asset_quadratic(market, config, *, rtol=1e-10, atol=1e-12):
    """Integrate A_u=gamma*Sigma/2-4ADA, B_u=-mu-4ADB and the constant equation.

    Integrate lot-scaled coefficients, in currency units, so absolute tolerances
    do not swamp small physical A entries in the source's large inventory units.
    Boundary indicators are omitted in the derivation and enforced at quote time.
    """
    if not all(math.isfinite(v) and v > 0 for v in (rtol, atol)):
        raise ValueError("coefficient tolerances must be finite and positive")
    d, e, f, g = np.zeros((4, 2))
    for asset, specification in enumerate(market.assets):
        for bucket in specification.sizes:
            _units(bucket.size, config.inventory_steps[asset], "request size")
            for flow in specification.flows:
                weight = bucket.rate_per_side * flow.probability * bucket.size
                if weight == 0:
                    continue
                first, second = bucket.fill_model.hamiltonian_derivatives(flow.cost_per_unit)
                d[asset] += weight * second
                e[asset] += weight * bucket.size * first
                f[asset] += weight * bucket.size**2 * second
                g[asset] += weight * bucket.fill_model.hamiltonian(flow.cost_per_unit)
    steps = np.asarray(config.inventory_steps)
    scales = np.r_[np.outer(steps, steps).ravel(), steps, 1]
    risk = config.risk_aversion / 2 * market.covariance
    drift = np.array([a.drift for a in market.assets])

    def rhs(time, scaled):
        coefficients = scaled / scales
        a, b = coefficients[:4].reshape(2, 2), coefficients[4:6]
        da = risk - 4 * (a * d) @ a
        db = -drift - 4 * a @ (d * b)
        diagonal = np.diag(a)
        dc = -(2 * g.sum() + 2 * e @ diagonal + f @ diagonal**2 + d @ b**2)
        return np.r_[da.ravel(), db, dc] * scales

    times = np.linspace(0, market.horizon, config.time_steps + 1)
    solution = solve_ivp(
        rhs, (0, market.horizon), np.zeros(7), method="DOP853", t_eval=times, rtol=rtol, atol=atol
    )
    if not solution.success or not np.all(np.isfinite(solution.y)):
        raise ValueError("matrix coefficient integration failed: " + solution.message)
    coefficients = solution.y.T[::-1] / scales
    return TwoAssetQuadraticSolution(
        market,
        config,
        times,
        coefficients[:, :4].reshape(-1, 2, 2),
        coefficients[:, 4:6],
        coefficients[:, 6],
    )
