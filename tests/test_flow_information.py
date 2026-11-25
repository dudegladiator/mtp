from dataclasses import replace

import numpy as np
import pytest

from mtp.events import RFQ, EventTape, Flow, MarketConfig, Opportunity, SizeBucket
from mtp.forward import evaluate_policy
from mtp.hit_ratio import HitRatioTarget
from mtp.inventory_control import ControlConfig, solve_inventory
from mtp.policies import HitRatioPolicy, InventoryPolicy, QuadraticPolicy
from mtp.quadratic_control import solve_quadratic
from mtp.service_control import solve_service_control
from mtp.simulation import DealerConfig, run_simulation


@pytest.mark.parametrize("kind", ["target", "inventory", "quadratic"])
def test_policy_cost_estimates_do_not_change_charged_costs_or_fill_dynamics(kind):
    estimated = MarketConfig((SizeBucket(1, 2),), (Flow("standard", 1, 0),))
    actual = replace(estimated, flows=(Flow("standard", 1, 0.7),))
    config = ControlConfig(2, time_steps=40)
    target = HitRatioTarget(0.3, 5)
    policy = (
        HitRatioPolicy(solve_service_control(estimated, config, target))
        if kind == "target"
        else InventoryPolicy(solve_inventory(estimated, config))
        if kind == "inventory"
        else QuadraticPolicy(solve_quadratic(estimated, config))
    )
    dealer = DealerConfig(2)
    expected = evaluate_policy(estimated, policy, dealer, service_target=target)
    charged = evaluate_policy(actual, policy, dealer, service_target=target)
    np.testing.assert_allclose(charged.probabilities, expected.probabilities, atol=5e-9, rtol=1e-7)
    before, after = expected.summary(), charged.summary()
    assert before["pnl"] - after["pnl"] == pytest.approx(0.7 * after["filled_volume"])
    assert after["by_flow"]["standard"]["flow_cost"] == pytest.approx(after["flow_cost"])
    assert after["by_flow"]["standard"]["filled_volume"] == pytest.approx(after["filled_volume"])
    tape = EventTape(actual, 0, (Opportunity(RFQ(1, "bid", 1, "standard", 100), 0),), 100)
    replay = run_simulation(tape, policy, dealer, service_target=target).summary()
    assert replay["flow_cost"] == pytest.approx(0.7)
    assert replay["by_flow"]["standard"]["flow_cost"] == pytest.approx(0.7)
    assert replay["pnl"] == pytest.approx(replay["spread_revenue"] - 0.7)


def test_execution_parameters_still_must_match_when_cost_estimates_differ():
    market = MarketConfig((SizeBucket(1, 2),), (Flow("standard", 1),))
    policy = HitRatioPolicy(
        solve_service_control(market, ControlConfig(2, time_steps=40), HitRatioTarget(0.3, 5))
    )
    for actual in (
        replace(market, drift=0.1),
        replace(market, horizon=2),
        replace(market, sizes=(SizeBucket(1, 3),)),
        replace(market, flows=(Flow("other", 1, 0.4),)),
    ):
        with pytest.raises(ValueError, match="configuration"):
            evaluate_policy(actual, policy, DealerConfig(2))
        with pytest.raises(ValueError, match="configuration"):
            run_simulation(EventTape(actual, 0, (), 100), policy, DealerConfig(2))


def test_flow_expected_service_uses_original_volume_and_keeps_zero_flow_undefined():
    market = MarketConfig(
        (SizeBucket(1, 2),), (Flow("low", 0.75, 0.1), Flow("high", 0.25, 0.4), Flow("absent", 0))
    )
    policy = HitRatioPolicy(
        solve_service_control(market, ControlConfig(1, time_steps=40), HitRatioTarget(0.3, 5))
    )
    summary = evaluate_policy(market, policy, DealerConfig(1)).summary()
    flows = summary["by_flow"]
    assert flows["low"]["requested_volume"] == 3
    assert flows["high"]["requested_volume"] == 1
    assert flows["absent"]["size_weighted_service"] is None
    for metric in ("fills", "filled_volume", "spread_revenue", "flow_cost"):
        assert sum(row[metric] for row in flows.values()) == pytest.approx(summary[metric])
    assert sum(
        row["size_weighted_service"] * row["requested_volume"]
        for row in flows.values()
        if row["requested_volume"]
    ) / 4 == pytest.approx(summary["ratio_of_expected_volumes"])
