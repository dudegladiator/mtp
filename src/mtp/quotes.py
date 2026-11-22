"""Static quoting with the logistic RFQ fill curve."""

import math
from dataclasses import dataclass

import numpy as np
from numpy.typing import ArrayLike
from scipy.special import expit, wrightomega


@dataclass(frozen=True)
class LogisticQuoteModel:
    """Fill parameters in a single, consistent price unit."""

    alpha: float
    beta: float

    def __post_init__(self):
        if not math.isfinite(self.alpha):
            raise ValueError("alpha must be finite")
        if not math.isfinite(self.beta) or self.beta <= 0:
            raise ValueError("beta must be finite and positive")

    def fill_probability(self, offset: ArrayLike):
        """Return execution probability per opportunity for signed quote offsets."""
        offsets = np.asarray(offset, dtype=float)
        if not np.all(np.isfinite(offsets)):
            raise ValueError("offset must be finite")
        with np.errstate(over="ignore"):
            return expit(-(self.alpha + self.beta * offsets))

    def expected_revenue(self, offset: ArrayLike):
        """Return spread revenue per unit requested for one RFQ opportunity."""
        return np.asarray(offset, dtype=float) * self.fill_probability(offset)

    def _omega(self, value_slope: ArrayLike):
        slopes = np.asarray(value_slope, dtype=float)
        if not np.all(np.isfinite(slopes)):
            raise ValueError("value slope must be finite")
        with np.errstate(over="ignore", invalid="ignore"):
            argument = -self.alpha - self.beta * slopes - 1.0
        if not np.all(np.isfinite(argument)):
            raise ValueError("value slope is outside the representable float range")
        return wrightomega(argument)

    def optimal_offset(self, value_slope: ArrayLike = 0.0):
        """Maximize f(delta) * (delta - value_slope), per requested unit."""
        omega = self._omega(value_slope)
        with np.errstate(over="ignore", invalid="ignore"):
            # alpha + beta*delta = -log(omega) avoids cancellation for large omega.
            offset = np.where(
                omega > 1,
                (-self.alpha - np.log(np.maximum(omega, 1.0))) / self.beta,
                np.asarray(value_slope) + (1.0 + omega) / self.beta,
            )
        if not np.all(np.isfinite(offset)):
            raise ValueError("optimal offset is outside the representable float range")
        return float(offset) if offset.ndim == 0 else offset

    def hamiltonian(self, value_slope: ArrayLike):
        """Return sup f(delta) * (delta - p), excluding arrival rate and size."""
        with np.errstate(over="ignore"):
            value = self._omega(value_slope) / self.beta
        if not np.all(np.isfinite(value)):
            raise ValueError("Hamiltonian is outside the representable float range")
        return float(value) if value.ndim == 0 else value

    def hamiltonian_derivatives(self, value_slope: ArrayLike):
        """Return first and second derivatives of the per-unit Hamiltonian."""
        omega = self._omega(value_slope)
        inverse = 1.0 / (1.0 + omega)
        first = -omega * inverse
        second = -self.beta * first * inverse**2
        if first.ndim == 0:
            return float(first), float(second)
        return first, second
