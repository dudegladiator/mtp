import pytest

from mtp.events import Flow, MarketConfig, SizeBucket
from mtp.hit_ratio import QualityTarget
from mtp.inventory_control import ControlConfig
from mtp.quality_comparison import compare_quality
from mtp.simulation import DealerConfig


def test_unit_weights_and_zero_strength_controls_share_tapes_and_common_scores():
    market = MarketConfig((SizeBucket(1, 2),), (Flow("low", 0.5), Flow("high", 0.5, 0.8)))
    config = ControlConfig(2, time_steps=20, risk_aversion=0.03)
    for strength, sensitivity in ((5, 0), (0, 2)):
        target = QualityTarget.from_costs(market, 0.2, strength, sensitivity=sensitivity)
        report, samples, quotes = compare_quality(market, DealerConfig(2), config, target, 10, 4)
        assert len(samples) == 12 and {s["seed"] for s in samples} == {10, 11, 12, 13}
        baseline = "raw" if sensitivity == 0 else "risk_only"
        assert report["paired_quality_minus_" + baseline]["objective"]["mean"] == pytest.approx(
            0, abs=1e-10
        )
        assert all(
            p["forward"]["service_weights"] == dict(target.weights)
            for p in report["policies"].values()
        )
        assert len(report["time_refinement"]) == 2
        assert quotes and {q["flow"] for q in quotes} == {"low", "high"}
        for row in samples:
            assert row["flow_cost"] == pytest.approx(0.8 * row["flow_high_filled_volume"])
            assert row["objective"] == pytest.approx(
                row["economic_objective"] - row["service_penalty"]
            )


def test_comparison_holds_cost_information_and_evaluation_weights_constant():
    market = MarketConfig((SizeBucket(1, 2),), (Flow("low", 0.5), Flow("high", 0.5, 0.8)))
    target = QualityTarget.from_costs(market, 0.2, 8, sensitivity=2)
    result, _, quotes = compare_quality(
        market, DealerConfig(2), ControlConfig(2, time_steps=20, risk_aversion=0.03), target, 20, 4
    )
    for policy in result["policies"].values():
        assert policy["cost_estimates"] == dict(low=0, high=0.8)
        assert policy["forward"]["service_measure"] == "quality_adjusted"
        assert policy["forward"]["weighted_requested_volume"] == pytest.approx(
            2 * (1 + dict(target.weights)["high"])
        )
    for name in ("raw", "risk_only"):
        paired = result["paired_quality_minus_" + name]
        assert paired["pnl"]["samples"] == 4
        assert (
            paired["objective"]["lower"]
            <= paired["objective"]["mean"]
            <= paired["objective"]["upper"]
        )
    by_flow = {
        row["flow"]: row for row in quotes if row["policy"] == "quality" and row["inventory"] == 0
    }
    assert by_flow["low"]["applied_dual"] * dict(target.weights)["high"] == pytest.approx(
        by_flow["high"]["applied_dual"]
    )
