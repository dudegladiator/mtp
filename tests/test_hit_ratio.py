from dataclasses import replace

import numpy as np
import pytest
from scipy.optimize import minimize

from mtp.events import Flow, MarketConfig, SizeBucket
from mtp.hit_ratio import HitRatioTarget, quote_marks, solve_hit_ratio
from mtp.quotes import LogisticQuoteModel


def market():
    return MarketConfig(
        (SizeBucket(1, 2, LogisticQuoteModel(-2, 1)), SizeBucket(5, 1, LogisticQuoteModel(0, 2))),
        (Flow("standard", 1),),
    )


def test_hand_case_and_zero_strength_recover_independent_quotes():
    model = replace(market(), sizes=market().sizes[:1])
    result = solve_hit_ratio(model, np.zeros(2), HitRatioTarget(0.5, 10))
    assert result.dual == pytest.approx(0, abs=1e-11)
    np.testing.assert_allclose(result.offsets, 2, atol=1e-10)
    assert result.service == pytest.approx(0.5)
    assert result.hamiltonian == pytest.approx(4)
    slopes = np.array([0.3, -0.2])
    result = solve_hit_ratio(model, slopes, HitRatioTarget(0.9, 0))
    np.testing.assert_array_equal(result.offsets, model.sizes[0].fill_model.optimal_offset(slopes))
    assert result.dual == 0 and result.residual == 0


def test_dual_control_matches_independent_concave_fill_probability_optimization():
    model = market()
    target = HitRatioTarget(0.4, 7)
    slopes = np.array([0.3, -0.2, 0.5, -0.1])
    result = solve_hit_ratio(model, slopes, target)
    marks = quote_marks(model)
    weights = np.array([b.size * b.rate_per_side * f.probability for _, b, f in marks])
    W = weights.sum()

    def objective(probabilities):
        deltas = np.array(
            [
                (np.log((1 - x) / x) - b.fill_model.alpha) / b.fill_model.beta
                for x, (_, b, _) in zip(probabilities, marks)
            ]
        )
        service = weights @ probabilities / W
        return -(
            weights @ (probabilities * (deltas - slopes))
            - target.strength * W / 2 * (service - target.level) ** 2
        )

    oracle = minimize(
        objective,
        np.full(4, 0.3),
        method="L-BFGS-B",
        bounds=[(1e-8, 1 - 1e-8)] * 4,
        options=dict(ftol=1e-14, gtol=1e-8, maxiter=500),
    )
    assert oracle.success
    assert result.hamiltonian == pytest.approx(-oracle.fun, abs=1e-8)
    probabilities = np.array(
        [b.fill_model.fill_probability(delta) for delta, (_, b, _) in zip(result.offsets, marks)]
    )
    np.testing.assert_allclose(probabilities, oracle.x, atol=1e-6)
    assert result.service == pytest.approx(weights @ probabilities / W)
    assert abs(result.dual / target.strength + result.service - target.level) < 1e-11
    dual_value = sum(
        w * b.fill_model.hamiltonian(p - float(result.dual))
        for w, p, (_, b, _) in zip(weights, slopes, marks)
    )
    dual_value += W * (
        -float(result.dual) * target.level + float(result.dual) ** 2 / (2 * target.strength)
    )
    assert result.hamiltonian == pytest.approx(dual_value, abs=1e-9)


def test_blocked_marks_keep_original_volume_denominator_and_all_blocked_penalty():
    model = market()
    target = HitRatioTarget(0.8, 5)
    active = np.array([True, False, False, False])
    result = solve_hit_ratio(model, np.zeros(4), target, admissible=active)
    assert result.capacity == pytest.approx(2 / 14)
    assert 0 <= result.service <= result.capacity < target.level
    assert result.dual > 0
    assert np.all(np.isnan(result.offsets[~active]))
    blocked = solve_hit_ratio(model, np.zeros(4), target, admissible=np.zeros(4, dtype=bool))
    assert blocked.service == 0 and blocked.capacity == 0
    assert blocked.dual == pytest.approx(target.strength * target.level)
    assert blocked.hamiltonian == pytest.approx(-target.strength * 14 / 2 * target.level**2)


def test_batched_solutions_match_scalar_calls_and_soft_target_direction():
    model = market()
    target = HitRatioTarget(0.6, 3)
    slopes = np.array([[0.0, 0.0, 0.0, 0.0], [0.1, -0.2, 0.3, 0.4]])
    batched = solve_hit_ratio(model, slopes, target)
    for i, p in enumerate(slopes):
        scalar = solve_hit_ratio(model, p, target)
        np.testing.assert_allclose(batched.offsets[i], scalar.offsets, atol=1e-10)
        assert batched.service[i] == pytest.approx(scalar.service)
    low = solve_hit_ratio(model, np.zeros(4), HitRatioTarget(0.1, 3))
    assert low.dual < 0 < batched.dual[0]
    assert low.service < batched.service[0]
    for array in (batched.offsets, batched.service, batched.dual):
        with pytest.raises(ValueError):
            array.setflags(write=True)


@pytest.mark.parametrize("level,strength", [(0, 1), (1, 1), (0.5, -1), (np.nan, 1)])
def test_invalid_targets_are_rejected(level, strength):
    with pytest.raises(ValueError):
        HitRatioTarget(level, strength)


def test_invalid_menus_and_nonconvergence_are_explicit():
    model = market()
    target = HitRatioTarget(0.4, 20)
    with pytest.raises(ValueError, match="shape"):
        solve_hit_ratio(model, np.zeros(3), target)
    with pytest.raises(ValueError, match="finite"):
        solve_hit_ratio(model, np.full(4, np.nan), target)
    with pytest.raises(ValueError, match="volume"):
        solve_hit_ratio(
            replace(model, sizes=(replace(model.sizes[0], rate_per_side=0),)), np.zeros(2), target
        )
    with pytest.raises(ValueError, match="converg"):
        solve_hit_ratio(model, np.zeros(4), target, max_iterations=1)
