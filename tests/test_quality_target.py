from dataclasses import replace

import numpy as np
import pytest
from scipy.optimize import minimize

from mtp.events import Flow, MarketConfig, SizeBucket
from mtp.hit_ratio import (
    HitRatioTarget,
    QualityTarget,
    opportunity_volume,
    quote_marks,
    solve_hit_ratio,
)
from mtp.inventory_control import ControlConfig, solve_inventory
from mtp.quotes import LogisticQuoteModel
from mtp.service_control import solve_service_control, solve_service_quadratic


def market():
    return MarketConfig(
        (SizeBucket(1, 2, LogisticQuoteModel(0.2, 1.3)), SizeBucket(3, 0.5)),
        (Flow("low", 0.65), Flow("high", 0.35, 0.6)),
    )


@pytest.mark.parametrize("strength", [0.5, 8, 40])
def test_weighted_dual_matches_independent_concave_optimization(strength):
    model = market()
    target = QualityTarget(0.35, strength, (("low", 1), ("high", 0.2)))
    marks = quote_marks(model)
    slopes = np.array([0.2, 0.8, -0.1, 0.5, 0.4, 1, 0, 0.6])
    active = np.array([True, True, True, True, False, False, True, True])
    result = solve_hit_ratio(model, slopes, target, admissible=active)
    v = np.array([b.size * b.rate_per_side * f.probability for _, b, f in marks])
    w = np.array([dict(target.weights)[f.name] for _, _, f in marks])
    W = v @ w
    indices = np.flatnonzero(active)

    def objective(probabilities):
        deltas = np.array(
            [
                (np.log((1 - x) / x) - marks[j][1].fill_model.alpha) / marks[j][1].fill_model.beta
                for x, j in zip(probabilities, indices)
            ]
        )
        service = (v[active] * w[active]) @ probabilities / W
        cash = v[active] @ (probabilities * (deltas - slopes[active]))
        return -(cash - strength * W / 2 * (service - target.level) ** 2)

    oracle = minimize(
        objective,
        np.full(len(indices), 0.2),
        method="L-BFGS-B",
        bounds=[(1e-8, 1 - 1e-8)] * len(indices),
        options=dict(ftol=1e-14, gtol=1e-8, maxiter=500),
    )
    assert oracle.success
    assert result.hamiltonian == pytest.approx(-oracle.fun, abs=1e-8)
    actual = np.array([marks[j][1].fill_model.fill_probability(result.offsets[j]) for j in indices])
    np.testing.assert_allclose(actual, oracle.x, atol=2e-6)
    assert result.capacity == pytest.approx((v[active] * w[active]).sum() / W)
    assert abs(result.residual) <= 1e-11
    assert result.dual == pytest.approx(strength * (target.level - result.service), abs=1e-9)
    dual_value = sum(
        v[j] * marks[j][1].fill_model.hamiltonian(slopes[j] - w[j] * result.dual) for j in indices
    ) + W * (-result.dual * target.level + result.dual**2 / (2 * strength))
    assert result.hamiltonian == pytest.approx(dual_value, abs=1e-9)


def test_unit_weights_and_common_weight_scaling_recover_raw_control():
    model = market()
    config = ControlConfig(3, risk_aversion=0.3, time_steps=40)
    raw = solve_service_control(model, config, HitRatioTarget(0.3, 7))
    unit = solve_service_control(model, config, QualityTarget(0.3, 7, (("low", 1), ("high", 1))))
    np.testing.assert_array_equal(unit.values, raw.values)
    np.testing.assert_array_equal(unit.controls_at(0, 0).offsets, raw.controls_at(0, 0).offsets)
    common = solve_service_control(
        model, config, QualityTarget(0.3, 7, (("low", 0.4), ("high", 0.4)))
    )
    rescaled = solve_service_control(model, config, HitRatioTarget(0.3, 2.8))
    np.testing.assert_allclose(common.values, rescaled.values, atol=1e-9)
    np.testing.assert_allclose(
        common.controls_at(0, 0).offsets, rescaled.controls_at(0, 0).offsets, atol=1e-9
    )
    zero = solve_service_control(model, config, QualityTarget(0.3, 0, (("low", 1), ("high", 0.2))))
    np.testing.assert_array_equal(zero.values, solve_inventory(model, config).values)


def test_zero_weight_flow_keeps_cash_rewards_and_all_blocked_penalty():
    model = market()
    target = QualityTarget(0.4, 5, (("low", 1), ("high", 0)))
    slopes = np.zeros(8)
    result = solve_hit_ratio(model, slopes, target)
    for j, (_, bucket, flow) in enumerate(quote_marks(model)):
        if flow.name == "high":
            assert result.offsets[j] == pytest.approx(bucket.fill_model.optimal_offset())
    blocked = solve_hit_ratio(model, slopes, target, admissible=np.zeros(8, dtype=bool))
    W = 0.65 * opportunity_volume(model)
    assert opportunity_volume(model, target) == pytest.approx(W)
    assert blocked.service == 0 and blocked.capacity == 0
    assert blocked.dual == pytest.approx(2)
    assert blocked.hamiltonian == pytest.approx(-5 * W / 2 * 0.4**2)
    assert np.all(np.isnan(blocked.offsets))
    for field in (result.offsets, result.dual, result.service):
        with pytest.raises(ValueError):
            field.setflags(write=True)


def test_cost_weights_are_explicit_and_batched_controls_match_scalar_calls():
    model = market()
    target = QualityTarget.from_costs(model, 0.3, 5, sensitivity=2)
    assert dict(target.weights) == pytest.approx(dict(low=1, high=np.exp(-1.2)))
    slopes = np.array([np.zeros(8), np.linspace(-0.1, 0.8, 8)])
    batched = solve_hit_ratio(model, slopes, target)
    for i, menu in enumerate(slopes):
        scalar = solve_hit_ratio(model, menu, target)
        np.testing.assert_allclose(batched.offsets[i], scalar.offsets, atol=1e-10)
    with pytest.raises(ValueError, match="numerical"):
        solve_service_quadratic(model, ControlConfig(3, time_steps=40), target)


@pytest.mark.parametrize(
    "weights",
    [
        (("low", -1), ("high", 1)),
        (("low", np.nan),),
        (("low", np.inf),),
        (("low", 1), ("low", 0.5)),
        (),
        (("", 1),),
    ],
)
def test_invalid_quality_weights_are_rejected(weights):
    with pytest.raises(ValueError, match="weight"):
        QualityTarget(0.3, 5, weights)


def test_weighted_intensity_must_be_positive_and_match_all_flow_names():
    for weights in ((("low", 1),), (("low", 0), ("high", 0))):
        with pytest.raises(ValueError):
            solve_hit_ratio(market(), np.zeros(8), QualityTarget(0.3, 5, weights))
    absent = replace(market(), flows=(Flow("low", 0), Flow("high", 1)))
    with pytest.raises(ValueError, match="volume"):
        opportunity_volume(absent, QualityTarget(0.3, 5, (("low", 1), ("high", 0))))
    for sensitivity in (-1, np.nan, np.inf):
        with pytest.raises(ValueError, match="sensitivity"):
            QualityTarget.from_costs(market(), 0.3, 5, sensitivity=sensitivity)
