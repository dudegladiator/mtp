"""Uncertainty for independent seeded simulation samples."""

import numpy as np
from scipy.stats import t


def mean_interval(samples, confidence: float = 0.95) -> dict:
    values = np.asarray(samples, dtype=float)
    if values.ndim != 1 or len(values) < 2 or not np.all(np.isfinite(values)):
        raise ValueError("mean interval needs at least two finite scalar samples")
    if not 0 < confidence < 1:
        raise ValueError("confidence must be between zero and one")
    mean = float(values.mean())
    standard_error = float(values.std(ddof=1) / np.sqrt(len(values)))
    half_width = float(t.ppf((1 + confidence) / 2, len(values) - 1)) * standard_error
    return dict(
        mean=mean,
        standard_error=standard_error,
        lower=mean - half_width,
        upper=mean + half_width,
        confidence=confidence,
        samples=len(values),
    )
