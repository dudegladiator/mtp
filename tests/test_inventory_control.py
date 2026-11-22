from dataclasses import replace

import numpy as np
import pytest
from scipy.integrate import solve_ivp

from mtp.events import Flow, MarketConfig, SizeBucket
from mtp.inventory_control import ControlConfig, solve_inventory
from mtp.quotes import LogisticQuoteModel


def market(rate=2, **kwargs):
    return MarketConfig(
        sizes=(SizeBucket(1, rate, LogisticQuoteModel(0, 1)),),
        flows=(Flow("standard", 1),),
        **kwargs,
    )


def test_no_arrivals_matches_analytic_solution_at_every_grid_point():
    model = market(0, drift=0.2, volatility=1.5)
    config = ControlConfig(2, risk_aversion=0.3, time_steps=10, terminal_cost_per_unit=0.4)
    solution = solve_inventory(model, config)
    q = solution.inventories
    expected = -0.4 * abs(q) + (1 - solution.times[:, None]) * (0.2 * q - 0.5 * 0.3 * 1.5**2 * q**2)

    np.testing.assert_allclose(solution.values, expected, atol=1e-14)
    assert solution.value_at(0.15, 1) == pytest.approx(-0.4 + 0.85 * (0.2 - 0.5 * 0.3 * 1.5**2))


def test_terminal_cost_and_flow_cost_enter_the_quote_slope_once():
    model = replace(market(), flows=(Flow("costly", 1, 0.2),))
    solution = solve_inventory(model, ControlConfig(2, terminal_cost_per_unit=0.3))

    np.testing.assert_allclose(solution.values[-1], -0.3 * abs(solution.inventories))
    assert solution.quote(1, 1, "bid", 1, "costly") == pytest.approx(
        model.sizes[0].fill_model.optimal_offset(0.2 + 0.3)
    )
    assert solution.quote(1, 1, "ask", 1, "costly") == pytest.approx(
        model.sizes[0].fill_model.optimal_offset(0.2 - 0.3)
    )


def test_symmetric_solution_and_inventory_risk_quote_skew():
    solution = solve_inventory(market(), ControlConfig(4, risk_aversion=0.5))
    np.testing.assert_allclose(solution.values, solution.values[:, ::-1], atol=1e-14)
    neutral = solution.quote(0, 0, "bid", 1, "standard")
    assert solution.quote(0, 2, "bid", 1, "standard") > neutral
    assert solution.quote(0, 2, "ask", 1, "standard") < neutral
    assert solution.quote(0, 2, "bid", 1, "standard") == pytest.approx(
        solution.quote(0, -2, "ask", 1, "standard")
    )


def test_terminal_zero_cost_reduces_to_static_but_capacity_has_value_before_terminal():
    solution = solve_inventory(market(), ControlConfig(1, risk_aversion=0))
    static = market().sizes[0].fill_model.optimal_offset()
    assert solution.quote(1, 0, "bid", 1, "standard") == static
    assert abs(solution.quote(0, 0, "bid", 1, "standard") - static) > 1e-3
    with pytest.raises(ValueError, match="limit"):
        solution.quote(0, 1, "bid", 1, "standard")


def test_reference_ode_and_time_refinement_agree():
    model = market()
    configs = [ControlConfig(2, risk_aversion=0.3, time_steps=n) for n in (40, 80, 160)]
    solutions = [solve_inventory(model, c) for c in configs]
    coarse, medium, fine = solutions
    error1 = np.max(abs(coarse.values - medium.values[::2]))
    error2 = np.max(abs(medium.values - fine.values[::2]))
    assert error2 < 0.6 * error1

    # Independent scalar ODE assembly with direct logistic objective at its optimum.
    q = np.arange(-2, 3)

    def rhs(t, values):
        derivative = -0.5 * 0.3 * q**2
        for i in range(5):
            for j in (i - 1, i + 1):
                if 0 <= j < 5:
                    p = values[i] - values[j]
                    delta = model.sizes[0].fill_model.optimal_offset(p)
                    derivative[i] += 2 * (delta - p) / (1 + np.exp(delta))
        return derivative

    reference = solve_ivp(rhs, (0, 1), np.zeros(5), rtol=1e-10, atol=1e-12)
    assert reference.success
    np.testing.assert_allclose(fine.values[0], reference.y[:, -1], atol=0.002)


def test_grid_supports_declared_decimal_sizes_and_solution_is_immutable():
    model = replace(market(), sizes=(SizeBucket(0.1, 2),))
    solution = solve_inventory(model, ControlConfig(0.3, inventory_step=0.1))
    np.testing.assert_allclose(solution.inventories, [-0.3, -0.2, -0.1, 0, 0.1, 0.2, 0.3])
    assert np.isfinite(solution.quote(0.2, 0.2, "bid", 0.1, "standard"))
    original = solution.values.copy()
    copied = replace(solution, values=original)
    original[:] = 0
    np.testing.assert_array_equal(copied.values, solution.values)
    for array in (solution.times, solution.inventories, solution.values):
        with pytest.raises(ValueError):
            array.setflags(write=True)


@pytest.mark.parametrize(
    "parameters",
    [
        {"risk_aversion": -1},
        {"inventory_step": 0},
        {"time_steps": 0},
        {"time_steps": 1.5},
        {"time_steps": True},
        {"inventory_limit": 0.3},
        {"terminal_cost_per_unit": -1},
        {"risk_aversion": float("nan")},
    ],
)
def test_invalid_control_parameters_are_rejected(parameters):
    with pytest.raises(ValueError):
        ControlConfig(**({"inventory_limit": 2} | parameters))


def test_solver_rejects_unstable_time_step_and_off_grid_request_sizes():
    with pytest.raises(ValueError, match="time step"):
        solve_inventory(market(10), ControlConfig(2, time_steps=10))
    with pytest.raises(ValueError, match="size"):
        solve_inventory(replace(market(), sizes=(SizeBucket(0.5, 2),)), ControlConfig(2))


def test_solver_rejects_unrepresentable_values_without_numeric_warnings():
    with pytest.raises(ValueError, match="representable"):
        solve_inventory(market(0), ControlConfig(2, risk_aversion=1e308))


@pytest.mark.parametrize("time,inventory", [(-0.1, 0), (1.1, 0), (0, 0.5), (0, 3)])
def test_value_lookup_rejects_time_or_inventory_outside_the_solution(time, inventory):
    solution = solve_inventory(market(), ControlConfig(2))
    with pytest.raises(ValueError):
        solution.value_at(time, inventory)


def test_single_step_matches_hand_assembled_size_flow_and_boundary_terms():
    model = MarketConfig(
        (
            SizeBucket(1, 0.2, LogisticQuoteModel(-2, 1)),
            SizeBucket(2, 0.3, LogisticQuoteModel(0, 2)),
        ),
        (Flow("free", 0.4), Flow("costly", 0.6, 0.3)),
        drift=0.1,
    )
    config = ControlConfig(2, risk_aversion=0.2, terminal_cost_per_unit=0.4, time_steps=1)
    solution = solve_inventory(model, config)
    for i, q in enumerate(solution.inventories):
        expected = -0.4 * abs(q) + 0.1 * q - 0.1 * q**2
        for bucket in model.sizes:
            for sign in (-1, 1):
                after = q + sign * bucket.size
                if abs(after) > 2:
                    continue
                for flow in model.flows:
                    p = flow.cost_per_unit + (-0.4 * abs(q) + 0.4 * abs(after)) / bucket.size
                    optimum = bucket.fill_model.optimal_offset(p)
                    gain = (optimum - p) * bucket.fill_model.fill_probability(optimum)
                    expected += bucket.rate_per_side * flow.probability * bucket.size * gain
        assert solution.values[0, i] == pytest.approx(expected)
