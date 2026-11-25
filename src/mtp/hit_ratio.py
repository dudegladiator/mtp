"""BC2026 single-tier, size-weighted instantaneous service control."""

import math
from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class HitRatioTarget:
    level: float
    strength: float

    def __post_init__(self):
        if not math.isfinite(self.level) or not 0 < self.level < 1:
            raise ValueError("target level must be finite and strictly between zero and one")
        if not math.isfinite(self.strength) or self.strength < 0:
            raise ValueError("target strength must be finite and nonnegative")


@dataclass(frozen=True)
class HitRatioControl:
    offsets: np.ndarray
    dual: np.ndarray
    service: np.ndarray
    capacity: np.ndarray
    hamiltonian: np.ndarray
    residual: np.ndarray

    def __post_init__(self):
        for name in ("offsets", "dual", "service", "capacity", "hamiltonian", "residual"):
            array = np.asarray(getattr(self, name), dtype=float)
            object.__setattr__(
                self, name, np.frombuffer(array.tobytes(), dtype=float).reshape(array.shape)
            )


def quote_marks(market):
    return tuple(
        (side, bucket, flow)
        for bucket in market.sizes
        for side in ("bid", "ask")
        for flow in market.flows
    )


def opportunity_volume(market):
    volume = sum(b.size * b.rate_per_side * f.probability for _, b, f in quote_marks(market))
    if not math.isfinite(volume) or volume <= 0:
        raise ValueError("service control requires positive finite opportunity volume")
    return volume


def solve_hit_ratio(market, slopes, target, *, admissible=None, atol=1e-11, max_iterations=60):
    """Solve xi/kappa + r(xi) - target = 0 with safeguarded Newton iterations.

    Slopes include continuation differences and per-unit execution costs; their
    last axis follows quote_marks. Leading axes are independent state/time menus.
    Blocked marks retain their opportunity weight in W and have undefined offsets.
    """
    marks = quote_marks(market)
    p = np.asarray(slopes, dtype=float)
    if p.shape[-1:] != (len(marks),):
        raise ValueError("slope shape must end with the configured quote-mark count")
    if not np.all(np.isfinite(p)):
        raise ValueError("value slopes must be finite")
    active = (
        np.ones(p.shape, dtype=bool) if admissible is None else np.asarray(admissible, dtype=bool)
    )
    if active.shape != p.shape:
        raise ValueError("admissibility shape must match value slopes")
    if not math.isfinite(atol) or atol <= 0:
        raise ValueError("dual tolerance must be finite and positive")
    if type(max_iterations) is not int or max_iterations < 1:
        raise ValueError("max_iterations must be a positive integer")
    weights = np.array([b.size * b.rate_per_side * f.probability for _, b, f in marks])
    W = float(weights.sum())
    if not math.isfinite(W) or W <= 0:
        raise ValueError("service control requires positive finite opportunity volume")
    active_weights = active * weights
    capacity = active_weights.sum(axis=-1) / W
    kappa = target.strength
    dual = np.zeros(p.shape[:-1])
    if kappa:
        lower, upper = kappa * (target.level - capacity), np.full(dual.shape, kappa * target.level)
        dual = np.clip(dual, lower, upper)
        for _ in range(max_iterations):
            probability, derivative = np.empty_like(p), np.empty_like(p)
            for j, (_, bucket, _) in enumerate(marks):
                first, second = bucket.fill_model.hamiltonian_derivatives(p[..., j] - dual)
                probability[..., j], derivative[..., j] = -first, second
            service = np.sum(active_weights * probability, axis=-1) / W
            residual = dual / kappa + service - target.level
            done = abs(residual) <= atol
            if np.all(done):
                break
            lower = np.where((residual < 0) & ~done, dual, lower)
            upper = np.where((residual >= 0) & ~done, dual, upper)
            slope = np.sum(active_weights * derivative, axis=-1) / W
            candidate = dual - kappa * residual / (1 + kappa * slope)
            candidate = np.where(
                (candidate > lower) & (candidate < upper), candidate, lower + (upper - lower) / 2
            )
            dual = np.where(done, dual, candidate)
        else:
            raise ValueError("hit-ratio dual solve did not converge")
    offsets, probabilities = np.empty_like(p), np.empty_like(p)
    for j, (_, bucket, _) in enumerate(marks):
        offsets[..., j] = bucket.fill_model.optimal_offset(p[..., j] - dual)
        probabilities[..., j] = bucket.fill_model.fill_probability(offsets[..., j])
    service = np.sum(active_weights * probabilities, axis=-1) / W
    hamiltonian = np.sum(active_weights * probabilities * (offsets - p), axis=-1)
    hamiltonian -= kappa * W / 2 * (service - target.level) ** 2
    residual = dual / kappa + service - target.level if kappa else np.zeros(dual.shape)
    return HitRatioControl(
        np.where(active, offsets, np.nan), dual, service, capacity, hamiltonian, residual
    )
