from dataclasses import replace

import pytest

from mtp.events import Flow, MarketConfig, SizeBucket
from mtp.flow_comparison import compare_flows
from mtp.hit_ratio import HitRatioTarget
from mtp.inventory_control import ControlConfig
from mtp.simulation import DealerConfig


def test_equal_cost_and_zero_strength_controls_and_paired_samples():
    market = MarketConfig((SizeBucket(1, 2),), (Flow("low", 0.5), Flow("high", 0.5)))
    config = ControlConfig(2, time_steps=20)
    result, samples = compare_flows(market, DealerConfig(2), config, HitRatioTarget(0.2, 5), 10, 4)
    assert (
        result["policies"]["raw_unaware"]["forward"]
        == result["policies"]["raw_informed"]["forward"]
    )
    assert result["paired_informed_minus_unaware"]["objective"]["mean"] == 0
    assert len(samples) == 12
    assert {r["seed"] for r in samples} == {10, 11, 12, 13}
    for row in samples:
        assert (
            row["filled_volume"] == row["flow_low_filled_volume"] + row["flow_high_filled_volume"]
        )
    market = replace(market, flows=(Flow("low", 0.5), Flow("high", 0.5, 0.8)))
    result, _ = compare_flows(market, DealerConfig(2), config, HitRatioTarget(0.2, 0), 10, 4)
    assert result["paired_informed_minus_risk_only"]["objective"]["mean"] == pytest.approx(
        0, abs=1e-10
    )
    assert result["policies"]["raw_unaware"]["forward"]["flow_cost"] > 0


def test_informed_policy_reallocates_service_and_all_policies_pay_actual_costs():
    market = MarketConfig((SizeBucket(1, 2),), (Flow("low", 0.5), Flow("high", 0.5, 0.8)))
    result, _ = compare_flows(
        market, DealerConfig(2), ControlConfig(2, time_steps=40), HitRatioTarget(0.2, 5), 20, 4
    )
    informed = result["policies"]["raw_informed"]["forward"]
    unaware = result["policies"]["raw_unaware"]["forward"]
    assert (
        informed["by_flow"]["low"]["size_weighted_service"]
        > informed["by_flow"]["high"]["size_weighted_service"]
    )
    assert unaware["by_flow"]["low"]["size_weighted_service"] == pytest.approx(
        unaware["by_flow"]["high"]["size_weighted_service"]
    )
    for policy in result["policies"].values():
        actual = policy["forward"]
        assert actual["flow_cost"] == pytest.approx(
            0.8 * actual["by_flow"]["high"]["filled_volume"]
        )
        assert actual["objective"] == pytest.approx(
            actual["pnl"] - actual["inventory_risk_cost"] - actual["service_penalty"]
        )
