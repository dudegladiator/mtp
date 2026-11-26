from dataclasses import replace

import numpy as np
import pytest
from scipy.stats import t

from mtp.events import Flow, MarketConfig, SizeBucket
from mtp.hit_ratio import HitRatioTarget, QualityTarget
from mtp.inventory_control import ControlConfig
from mtp.service_frontier import SERVICE, ServiceCurve, compare_frontier, path_budget
from mtp.simulation import DealerConfig


def setup():
    market = MarketConfig((SizeBucket(1, 2),), (Flow("low", 0.5), Flow("high", 0.5, 0.8)))
    return market, DealerConfig(2), ControlConfig(2, risk_aversion=0.03, time_steps=40)


def test_matching_uses_common_quality_service_and_preserves_construction_targets():
    market, dealer, config = setup()
    score = QualityTarget.from_costs(market, 0.5, 0, sensitivity=2)
    levels = [0.03, 0.3, 0.6]
    raw = ServiceCurve(market, dealer, config, score, HitRatioTarget(0.3, 8), levels)
    quality = ServiceCurve(market, dealer, config, score, replace(score, strength=8), levels)
    desired = 0.5 * (max(raw.range[0], quality.range[0]) + min(raw.range[1], quality.range[1]))
    for curve in (raw, quality):
        point, match = curve.match(desired, tolerance=1e-5)
        assert abs(point["forward"]["time_average_instantaneous_service"] - desired) <= 1e-5
        assert match["absolute_error"] <= 1e-5
        assert match["initial_bracket"][0] <= match["target_level"] <= match["initial_bracket"][1]
        assert point["policy"].solution.target.level == match["target_level"]
        assert point["forward"]["service_weights"] == dict(score.weights)
        assert point["forward"]["service_penalty"] == 0
        assert point["forward"]["economic_objective"] == pytest.approx(
            point["forward"]["pnl"] - point["forward"]["inventory_risk_cost"]
        )
    assert raw.template.strength == quality.template.strength == 8
    assert score.strength == 0
    with pytest.raises(ValueError, match="sampled"):
        quality.match(0.99, tolerance=1e-5)


def test_matching_search_handles_nonmonotone_response_without_extrapolation():
    market, dealer, config = setup()
    score = QualityTarget.from_costs(market, 0.5, 0, sensitivity=0)
    curve = ServiceCurve(market, dealer, config, score, HitRatioTarget(0.3, 0), [0.1, 0.5, 0.9])
    # Two local crossings exist. The declared rule selects the first sampled bracket.
    curve.points = {
        level: {"forward": {"time_average_instantaneous_service": value}}
        for level, value in ((0.1, 0.1), (0.5, 0.5), (0.9, 0.1))
    }
    curve.point = lambda level: {
        "forward": {"time_average_instantaneous_service": 0.5 - abs(level - 0.5)}
    }
    _, match = curve.match(0.3, tolerance=1e-8)
    assert match["initial_bracket"] == [0.1, 0.5]
    assert match["target_level"] == pytest.approx(0.3)


def test_pilot_budget_uses_variance_precision_and_explicit_cap():
    pilot = [dict(pnl=x, economic_objective=2 * x) for x in (-2, -1, 1, 2)]
    budget = path_budget(pilot, half_width=0.5, minimum=8, maximum=256)
    n = budget["paths"]
    sd = np.std([-4, -2, 2, 4], ddof=1)
    assert t.ppf(0.975, n - 1) * sd / np.sqrt(n) <= 0.5
    assert t.ppf(0.975, n - 2) * sd / np.sqrt(n - 1) > 0.5
    assert not budget["capped"]
    capped = path_budget(pilot, half_width=0.01, minimum=8, maximum=16)
    assert capped["paths"] == 16 and capped["capped"]
    assert path_budget([dict(pnl=0, economic_objective=0)] * 4, 0.5, 8, 16)["paths"] == 8
    with pytest.raises(ValueError):
        path_budget(pilot, half_width=0, minimum=8, maximum=16)


def test_flat_family_and_matching_limits_are_reported_honestly():
    market, dealer, config = setup()
    score = QualityTarget.from_costs(market, 0.5, 0, sensitivity=2)
    curve = ServiceCurve(market, dealer, config, score, HitRatioTarget(0.3, 0), [0.1, 0.6])
    attained = curve.point(0.1)["forward"][SERVICE]
    point, match = curve.match(attained, tolerance=1e-8)
    assert match["iterations"] == 0 and match["initial_bracket"] == [0.1, 0.1]
    assert point["forward"][SERVICE] == attained
    with pytest.raises(ValueError, match="sampled"):
        curve.match(attained + 0.05, tolerance=1e-8)
    with pytest.raises(ValueError, match="tolerance"):
        compare_frontier(
            market,
            dealer,
            config,
            score,
            market,
            score.weights,
            8,
            [0.1, 0.6],
            [0.99],
            seed=20,
            pilot_paths=4,
            minimum_paths=4,
            maximum_paths=8,
            half_width=1,
            tolerance=0,
            forward_steps=20,
        )


def test_unit_weight_frontier_pairs_are_equal_with_disjoint_pilot_and_final_seeds():
    market, dealer, config = setup()
    market = replace(market, flows=tuple(replace(f, cost_per_unit=0) for f in market.flows))
    score = QualityTarget.from_costs(market, 0.5, 0, sensitivity=2)
    report, samples, curves = compare_frontier(
        market,
        dealer,
        config,
        score,
        market,
        score.weights,
        8,
        [0.03, 0.3, 0.6],
        [0.2, 0.99],
        seed=20,
        pilot_paths=4,
        minimum_paths=4,
        maximum_paths=8,
        half_width=1,
        tolerance=1e-4,
        forward_steps=20,
    )
    assert report["matches"][1]["status"] == "outside_overlap"
    matched = report["matches"][0]
    assert matched["status"] == "matched"
    assert matched["paired_quality_minus_raw"]["economic_objective"]["mean"] == 0
    assert matched["forward_quality_minus_raw"]["pnl"] == 0
    assert matched["absolute_pair_service_error"] <= 2e-4
    assert all(row["actual_cost_high"] == row["estimated_cost_high"] == 0 for row in curves)
    pilot = {row["seed"] for row in samples if row["stage"] == "pilot"}
    final = {row["seed"] for row in samples if row["stage"] == "validation"}
    assert pilot == {20, 21, 22, 23} and final == {24, 25, 26, 27}
    assert pilot.isdisjoint(final)
    assert matched["paired_quality_minus_raw"]["pnl"]["samples"] == len(final)
    assert matched["budget"]["observed_half_widths"] == dict(pnl=0, economic_objective=0)
    assert matched["numerical_checks"]["raw"]["fine_time_steps"] == 80
    assert report["risk_only"]["forward"]["service_penalty"] == 0


def test_estimation_ablation_preserves_actual_costs_and_common_reference_weights():
    market, dealer, config = setup()
    estimated = replace(
        market, flows=(market.flows[0], replace(market.flows[1], cost_per_unit=0.4))
    )
    score = QualityTarget.from_costs(market, 0.5, 0, sensitivity=2)
    template = QualityTarget.from_costs(estimated, 0.3, 8, sensitivity=2)
    report, samples, curves = compare_frontier(
        market,
        dealer,
        config,
        score,
        estimated,
        template.weights,
        8,
        [0.03, 0.3, 0.6],
        [0.2],
        seed=30,
        pilot_paths=4,
        minimum_paths=4,
        maximum_paths=8,
        half_width=1,
        tolerance=1e-4,
        forward_steps=20,
    )
    assert report["evaluation_target"]["weights"] == score.weights
    assert report["model_market"]["flows"][1]["cost_per_unit"] == 0.4
    assert report["actual_market"]["flows"][1]["cost_per_unit"] == 0.8
    assert any(row["scoring_weight_high"] != row["construction_weight_high"] for row in curves)
    for row in samples:
        assert row["flow_cost"] == pytest.approx(0.8 * row["flow_high_filled_volume"])
        assert row["filled_volume"] == pytest.approx(
            row["flow_low_filled_volume"] + row["flow_high_filled_volume"]
        )
    for policy in report["matches"][0]["policies"].values():
        assert policy["forward"]["service_weights"] == dict(score.weights)
