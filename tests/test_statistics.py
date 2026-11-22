import numpy as np
import pytest

from mtp.statistics import mean_interval


def test_student_interval_uses_sample_variance_and_declared_confidence():
    result = mean_interval([1, 2, 3, 4, 5])
    assert result["mean"] == 3
    assert result["standard_error"] == pytest.approx(np.sqrt(0.5))
    assert result["lower"] == pytest.approx(1.0367568385)
    assert result["upper"] == pytest.approx(4.9632431615)
    assert result["confidence"] == 0.95
    assert result["samples"] == 5


@pytest.mark.parametrize("values", [[], [1], [1, float("nan")]])
def test_interval_rejects_undefined_or_nonfinite_samples(values):
    with pytest.raises(ValueError):
        mean_interval(values)
