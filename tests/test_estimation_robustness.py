import pytest

from mtp.estimation_robustness import break_even_crossings, match_estimation_point
from mtp.events import Flow, MarketConfig, SizeBucket
from mtp.inventory_control import ControlConfig
from mtp.simulation import DealerConfig


def test_break_even_crossings_retain_exact_and_multiple_sampled_crossings():
    crossings = break_even_crossings([(0.0, 1.0), (0.5, 0.0), (1.0, -2.0), (1.5, 1.0)])

    assert crossings == [
        {
            "kind": "exact_sample",
            "bracket": [0.5, 0.5],
            "differences": [0.0, 0.0],
            "interpolated_estimate": 0.5,
        },
        {
            "kind": "sign_change",
            "bracket": [1.0, 1.5],
            "differences": [-2.0, 1.0],
            "interpolated_estimate": pytest.approx(4 / 3),
        },
    ]


def test_break_even_crossings_do_not_extrapolate_when_all_differences_have_one_sign():
    assert break_even_crossings([(0.0, 1.0), (0.5, 0.4), (1.0, 0.1)]) == []


def test_matching_one_estimate_uses_actual_scoring_and_reports_equal_weight_reduction():
    market = MarketConfig((SizeBucket(1, 2),), (Flow("low", 0.5), Flow("high", 0.5)))
    result = match_estimation_point(
        market,
        DealerConfig(2),
        ControlConfig(2, risk_aversion=0.03, time_steps=20),
        estimated_high_cost=0,
        quality_sensitivity=2,
        strength=8,
        levels=[0.03, 0.3, 0.6],
        desired_service=0.2,
        tolerance=1e-4,
        forward_steps=20,
    )

    assert result["status"] == "matched"
    assert result["actual_high_cost"] == result["estimated_high_cost"] == 0
    assert result["forward_quality_minus_raw"]["economic_objective"] == 0
    assert result["policies"]["raw"]["forward"] == result["policies"]["quality"]["forward"]
    assert result["absolute_pair_service_error"] <= 2e-4


def test_matching_one_estimate_retains_outside_overlap_as_an_exclusion():
    market = MarketConfig((SizeBucket(1, 2),), (Flow("low", 0.5), Flow("high", 0.5, 0.8)))
    result = match_estimation_point(
        market,
        DealerConfig(2),
        ControlConfig(2, risk_aversion=0.03, time_steps=20),
        estimated_high_cost=0.4,
        quality_sensitivity=2,
        strength=8,
        levels=[0.03, 0.3, 0.6],
        desired_service=0.99,
        tolerance=1e-4,
        forward_steps=20,
    )

    assert result["status"] == "outside_overlap"
    assert result["reason"] == "No extrapolation beyond sampled ranges"
    assert result["actual_high_cost"] == 0.8
    assert result["estimated_high_cost"] == 0.4


@pytest.mark.parametrize(
    "points",
    [
        [],
        [(0.0, 1.0), (0.0, -1.0)],
        [(1.0, 1.0), (0.0, -1.0)],
        [(0.0, float("nan")), (1.0, 1.0)],
        [(-0.1, 1.0), (1.0, -1.0)],
    ],
)
def test_break_even_crossings_require_a_finite_ordered_nonnegative_grid(points):
    with pytest.raises(ValueError):
        break_even_crossings(points)
