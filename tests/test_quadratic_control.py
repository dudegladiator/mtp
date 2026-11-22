from dataclasses import replace

import numpy as np
import pytest

from mtp.events import Flow, MarketConfig, SizeBucket
from mtp.inventory_control import ControlConfig
from mtp.quadratic_control import solve_quadratic
from mtp.quotes import LogisticQuoteModel


def market(rate=2, **kwargs):
    return MarketConfig(
        (SizeBucket(1, rate, LogisticQuoteModel(-2, 1)),), (Flow("standard", 1),), **kwargs
    )


def test_no_arrivals_matches_the_analytic_inventory_risk_and_drift_solution():
    model = market(0, drift=0.2, volatility=1.5)
    config = ControlConfig(4, risk_aversion=0.3, time_steps=40)
    solution = solve_quadratic(model, config)
    q = np.arange(-4, 5, dtype=float)
    for time in solution.times:
        expected = (1 - time) * (0.2 * q - 0.5 * 0.3 * 1.5**2 * q**2)
        np.testing.assert_allclose(solution.value_at(time, q), expected, atol=1e-12)


def test_zero_risk_and_drift_recover_static_quotes_and_constant_value():
    model = market()
    solution = solve_quadratic(model, ControlConfig(4, risk_aversion=0, time_steps=40))
    np.testing.assert_allclose(solution.coefficients[:, :2], 0, atol=1e-14)
    for time in (0, 0.37, 1):
        assert solution.value_at(time, 2) == pytest.approx(4 * (1 - time))
        assert solution.quote(time, 2, "bid", 1, "standard") == 2
        assert solution.quote(time, 2, "ask", 1, "standard") == 2


def test_curvature_matches_closed_form_scalar_riccati_and_symmetry():
    config = ControlConfig(4, risk_aversion=0.5, time_steps=80)
    solution = solve_quadratic(market(), config)
    # Two arrivals/side, size 1, H''(0)=1/8, so D=1/4.
    risk = 0.5 * config.risk_aversion
    expected = np.sqrt(risk) * np.tanh(np.sqrt(risk) * (1 - solution.times))
    np.testing.assert_allclose(solution.coefficients[:, 0], expected, atol=1e-10)
    assert np.min(solution.coefficients[:, 0]) >= 0
    np.testing.assert_allclose(
        solution.value_at(0, [-2, -1, 0, 1, 2]), solution.value_at(0, [2, 1, 0, -1, -2]), atol=1e-12
    )
    assert solution.quote(0, 2, "bid", 1, "standard") == pytest.approx(
        solution.quote(0, -2, "ask", 1, "standard")
    )


def test_positive_drift_makes_bids_tighter_and_asks_wider():
    neutral = solve_quadratic(market(), ControlConfig(4))
    bullish = solve_quadratic(market(drift=0.2), ControlConfig(4))
    assert bullish.coefficients[0, 1] < 0
    assert bullish.quote(0, 0, "bid", 1, "standard") < neutral.quote(0, 0, "bid", 1, "standard")
    assert bullish.quote(0, 0, "ask", 1, "standard") > neutral.quote(0, 0, "ask", 1, "standard")


def test_coefficients_satisfy_independently_assembled_quadratic_hjb_with_sizes_and_costs():
    model = MarketConfig(
        (SizeBucket(1, 2, LogisticQuoteModel(0, 1)), SizeBucket(2, 1, LogisticQuoteModel(1, 2))),
        (Flow("free", 0.4), Flow("costly", 0.6, 0.2)),
        drift=0.1,
        volatility=1.2,
    )
    gamma = 0.3
    solution = solve_quadratic(model, ControlConfig(4, risk_aversion=gamma, time_steps=2000))
    i = 1000
    h = solution.times[i + 1] - solution.times[i]
    for q in (-2.0, 0.0, 2.0):
        time = solution.times[i]
        derivative = (solution.value_at(time + h, q) - solution.value_at(time - h, q)) / (2 * h)
        rhs = model.drift * q - 0.5 * gamma * model.volatility**2 * q * q
        for bucket in model.sizes:
            for flow in model.flows:
                H = bucket.fill_model.hamiltonian(flow.cost_per_unit)
                first, second = bucket.fill_model.hamiltonian_derivatives(flow.cost_per_unit)
                for sign in (1, -1):
                    slope = (
                        solution.value_at(time, q) - solution.value_at(time, q + sign * bucket.size)
                    ) / bucket.size
                    rhs += (
                        bucket.rate_per_side
                        * flow.probability
                        * bucket.size
                        * (H + first * slope + 0.5 * second * slope * slope)
                    )
        assert -derivative == pytest.approx(rhs, rel=2e-6, abs=1e-7)


def test_terminal_boundary_lattice_and_array_ownership_contracts():
    solution = solve_quadratic(market(), ControlConfig(4))
    np.testing.assert_array_equal(solution.coefficients[-1], [0, 0, 0])
    assert solution.value_at(1, 3) == 0
    with pytest.raises(ValueError, match="limit"):
        solution.quote(0, 4, "bid", 1, "standard")
    with pytest.raises(ValueError, match="align"):
        solution.quote(0, 0.5, "bid", 1, "standard")
    with pytest.raises(ValueError, match="time"):
        solution.value_at(-1, 0)
    original = solution.coefficients.copy()
    copied = replace(solution, coefficients=original)
    original[:] = 0
    np.testing.assert_array_equal(copied.coefficients, solution.coefficients)
    with pytest.raises(ValueError):
        solution.coefficients.setflags(write=True)
    with pytest.raises(ValueError, match="terminal"):
        solve_quadratic(market(), ControlConfig(4, terminal_cost_per_unit=0.1))
    with pytest.raises(ValueError, match="size"):
        solve_quadratic(replace(market(), sizes=(SizeBucket(0.5, 2),)), ControlConfig(4))
