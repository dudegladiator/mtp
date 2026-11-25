from dataclasses import replace

import numpy as np
import pytest
from scipy.integrate import solve_ivp
from scipy.optimize import brentq

from mtp.events import Flow, MarketConfig, SizeBucket
from mtp.hit_ratio import HitRatioTarget, quote_marks
from mtp.inventory_control import ControlConfig, solve_inventory
from mtp.quadratic_control import solve_quadratic
from mtp.service_control import solve_service_control, solve_service_quadratic


def market(**kwargs):
    return MarketConfig((SizeBucket(1, 2),), (Flow("standard", 1, 0.1),), **kwargs)


def test_zero_strength_recovers_both_existing_control_models_and_quotes():
    model = market()
    config = ControlConfig(2, time_steps=80)
    target = HitRatioTarget(0.4, 0)
    numerical = solve_service_control(model, config, target)
    approximate = solve_service_quadratic(model, config, target)
    reference = solve_inventory(model, config)
    quadratic = solve_quadratic(model, config)
    np.testing.assert_array_equal(numerical.values, reference.values)
    np.testing.assert_array_equal(approximate.coefficients, quadratic.coefficients)
    for t in (0, 0.37, 1):
        assert numerical.quote(t, 0, "bid", 1, "standard") == pytest.approx(
            reference.quote(t, 0, "bid", 1, "standard")
        )
        assert approximate.quote(t, 0, "ask", 1, "standard") == pytest.approx(
            quadratic.quote(t, 0, "ask", 1, "standard")
        )


def test_all_blocked_values_equal_the_running_service_penalty():
    model = market()
    target = HitRatioTarget(0.4, 5)
    result = solve_service_control(model, ControlConfig(0, time_steps=20), target)
    expected = -5 * 4 / 2 * 0.4**2 * (1 - result.times)
    np.testing.assert_allclose(result.values[:, 0], expected, atol=1e-13)
    with pytest.raises(ValueError, match="limit"):
        result.quote(0, 0, "bid", 1, "standard")
    assert result.controls_at(0, 0).service == 0


def test_reference_converges_to_independent_exact_dual_hjb_and_controls():
    model = market()
    target = HitRatioTarget(0.3, 5)
    gamma = 0.3
    q = np.arange(-2, 3)
    fill = model.sizes[0].fill_model

    def rhs(t, values):
        derivative = -gamma / 2 * q * q
        for i in range(5):
            adjacent = [j for j in (i - 1, i + 1) if 0 <= j < 5]
            slopes = np.array([0.1 + values[i] - values[j] for j in adjacent])

            def response(dual):
                offsets = fill.optimal_offset(slopes - dual)
                return float(np.sum(fill.fill_probability(offsets)) / 2)

            dual = brentq(lambda x: x / 5 + response(x) - 0.3, -5 * (1 - 0.3), 5 * 0.3, xtol=1e-13)
            offsets = fill.optimal_offset(slopes - dual)
            probabilities = fill.fill_probability(offsets)
            derivative[i] += (
                2 * np.sum(probabilities * (offsets - slopes))
                - 5 * 4 / 2 * (response(dual) - 0.3) ** 2
            )
        return derivative

    oracle = solve_ivp(rhs, (0, 1), np.zeros(5), rtol=1e-10, atol=1e-12)
    assert oracle.success
    errors = []
    for steps in (80, 160):
        solution = solve_service_control(
            model, ControlConfig(2, risk_aversion=gamma, time_steps=steps), target
        )
        errors.append(np.max(abs(solution.values[0] - oracle.y[:, -1])))
        assert solution.max_dual_residual <= 2e-11
    assert errors[1] < 0.6 * errors[0]
    assert errors[1] < 0.01
    controls = solution.controls_at(np.array([0, 0.37, 1]), np.array([-2, 0, 2]))
    assert np.max(abs(controls.residual)) < 2e-11
    assert np.isnan(controls.offsets[0, 1]) and np.isnan(controls.offsets[2, 0])


def test_target_quadratic_satisfies_independent_expanded_hjb_and_uses_exact_greedy_dual():
    model = market(drift=0.1)
    target = HitRatioTarget(0.3, 5)
    config = ControlConfig(4, risk_aversion=0.3, time_steps=2000)
    result = solve_service_quadratic(model, config, target)
    base = solve_quadratic(model, config)
    np.testing.assert_allclose(result.coefficients[:, :2], base.coefficients[:, :2], atol=1e-10)
    assert np.max(abs(result.coefficients[:, 2] - base.coefficients[:, 2])) > 0.01
    t, h = 0.5, 0.0005
    dual = float(np.interp(t, result.times, result.closure_dual))
    for q in (-2.0, 0.0, 2.0):
        derivative = (result.value_at(t + h, q) - result.value_at(t - h, q)) / (2 * h)
        rhs = 0.1 * q - 0.15 * q * q
        r = 0.0
        for side, bucket, flow in quote_marks(model):
            sign = 1 if side == "bid" else -1
            p = (result.value_at(t, q) - result.value_at(t, q + sign)) / bucket.size - dual
            first, second = bucket.fill_model.hamiltonian_derivatives(flow.cost_per_unit)
            rhs += (
                bucket.rate_per_side
                * bucket.size
                * (
                    bucket.fill_model.hamiltonian(flow.cost_per_unit)
                    + first * p
                    + second * p * p / 2
                )
            )
            r += bucket.rate_per_side * bucket.size * (-first - second * p) / 4
        assert dual / target.strength + r - target.level == pytest.approx(0, abs=1e-12)
        rhs += 4 * (-dual * target.level + dual * dual / (2 * target.strength))
        assert -derivative == pytest.approx(rhs, rel=3e-6, abs=1e-6)
        controls = result.controls_at(t, q)
        assert abs(controls.residual) < 2e-11
    assert result.value_at(1, 2) == 0
    assert result.controls_at(0, 4).capacity == 0.5
    with pytest.raises(ValueError, match="terminal"):
        solve_service_quadratic(model, replace(config, terminal_cost_per_unit=0.1), target)


def test_broadcast_time_inventory_and_validation_and_immutable_arrays():
    model = market()
    config = ControlConfig(2, time_steps=40)
    target = HitRatioTarget(0.3, 5)
    for solution in (
        solve_service_control(model, config, target),
        solve_service_quadratic(model, config, target),
    ):
        times = np.array([0.0, 0.17, 0.71])
        q = np.array([-1.0, 0.0, 1.0])
        batch = solution.controls_at(times, q)
        for i in range(3):
            np.testing.assert_allclose(
                batch.offsets[i], solution.controls_at(times[i], q[i]).offsets, atol=1e-10
            )
        with pytest.raises(ValueError, match="align"):
            solution.controls_at(0, 0.5)
        with pytest.raises(ValueError, match="time"):
            solution.controls_at(-1, 0)
        with pytest.raises(ValueError, match="limit"):
            solution.quote(0, 2, "bid", 1, "standard")
        with pytest.raises(ValueError):
            solution.values.setflags(write=True) if hasattr(
                solution, "values"
            ) else solution.coefficients.setflags(write=True)
