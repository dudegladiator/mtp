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

    def optimal_offset(self) -> float:
        """Maximize expected spread revenue with zero inventory and flow costs."""
        offset = (1.0 + float(wrightomega(-self.alpha - 1.0))) / self.beta
        if not math.isfinite(offset):
            raise ValueError("optimal offset is outside the representable float range")
        return offset
