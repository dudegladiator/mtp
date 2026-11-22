import math

import numpy as np
import pytest
from scipy.optimize import minimize_scalar

from mtp.quotes import LogisticQuoteModel


def test_fill_probability_matches_hand_calculated_values():
    model = LogisticQuoteModel(alpha=0.0, beta=2.0)
    offsets = np.array([-math.log(3) / 2, 0.0, math.log(3) / 2])

    np.testing.assert_allclose(model.fill_probability(offsets), [0.75, 0.5, 0.25])
    assert model.fill_probability(0.0) == 0.5


def test_wider_quotes_reduce_fill_probability():
    model = LogisticQuoteModel(alpha=2.0, beta=1.5)

    assert np.all(np.diff(model.fill_probability(np.linspace(-2, 3, 100))) < 0)


def test_fill_probability_saturates_without_overflow():
    model = LogisticQuoteModel(alpha=2.0, beta=2.0)

    with np.errstate(all="raise"):
        probabilities = model.fill_probability([-1e308, -1000.0, 1000.0, 1e308])

    np.testing.assert_array_equal(probabilities, [1.0, 1.0, 0.0, 0.0])


@pytest.mark.parametrize("alpha", [math.nan, math.inf, -math.inf])
def test_model_rejects_nonfinite_intercept(alpha):
    with pytest.raises(ValueError, match="alpha"):
        LogisticQuoteModel(alpha=alpha, beta=1.0)


@pytest.mark.parametrize("beta", [0.0, -1.0, math.nan, math.inf, -math.inf])
def test_model_requires_finite_positive_price_sensitivity(beta):
    with pytest.raises(ValueError, match="beta"):
        LogisticQuoteModel(alpha=0.0, beta=beta)


@pytest.mark.parametrize("offset", [math.nan, math.inf, -math.inf, [0.0, math.nan]])
def test_fill_probability_rejects_nonfinite_offsets(offset):
    with pytest.raises(ValueError, match="offset"):
        LogisticQuoteModel(alpha=0.0, beta=1.0).fill_probability(offset)


def test_expected_revenue_matches_hand_calculated_values():
    model = LogisticQuoteModel(alpha=0.0, beta=math.log(3))

    np.testing.assert_allclose(model.expected_revenue([-1.0, 0.0, 1.0]), [-0.75, 0, 0.25])
    assert model.expected_revenue(1.0) == pytest.approx(0.25)


def test_expected_revenue_stays_finite_at_large_offsets():
    model = LogisticQuoteModel(alpha=2.0, beta=2.0)

    with np.errstate(all="raise"):
        revenues = model.expected_revenue([-1e308, 1e308])

    np.testing.assert_array_equal(revenues, [-1e308, 0.0])


def test_expected_revenue_rejects_nonfinite_offsets():
    with pytest.raises(ValueError, match="offset"):
        LogisticQuoteModel(alpha=0.0, beta=1.0).expected_revenue(math.nan)


def test_optimal_offset_has_an_exact_hand_calculated_solution():
    model = LogisticQuoteModel(alpha=-2.0, beta=1.0)

    assert model.optimal_offset() == pytest.approx(2.0)
    assert model.expected_revenue(model.optimal_offset()) == pytest.approx(1.0)


@pytest.mark.parametrize("alpha", [-5.0, 0.0, 2.0, 20.0])
@pytest.mark.parametrize("beta", [0.1, 1.0, 3.0])
def test_optimal_offset_matches_independent_objective_optimization(alpha, beta):
    model = LogisticQuoteModel(alpha=alpha, beta=beta)

    reference = minimize_scalar(
        lambda offset: -offset / (1 + math.exp(alpha + beta * offset)),
        bounds=(0, (max(0, -alpha) + 20) / beta),
        method="bounded",
        options={"xatol": 1e-11},
    )

    assert reference.success
    assert model.optimal_offset() * beta == pytest.approx(reference.x * beta, rel=1e-7)


@pytest.mark.parametrize("alpha", [-1000.0, -2.0, 0.0, 2.0, 1000.0])
def test_optimal_offset_is_finite_and_satisfies_the_first_order_condition(alpha):
    model = LogisticQuoteModel(alpha=alpha, beta=2.0)
    offset = model.optimal_offset()

    assert math.isfinite(offset)
    assert offset > 0
    residual = 1 - model.beta * offset * (1 - model.fill_probability(offset))
    assert abs(residual) < 1e-10


def test_price_unit_conversion_preserves_probabilities_and_optimal_prices():
    rupees = LogisticQuoteModel(alpha=2.0, beta=200.0)
    paise = LogisticQuoteModel(alpha=2.0, beta=2.0)

    assert paise.optimal_offset() == pytest.approx(100 * rupees.optimal_offset())
    assert paise.fill_probability(1.0) == rupees.fill_probability(0.01)
    assert paise.expected_revenue(1.0) == pytest.approx(100 * rupees.expected_revenue(0.01))


def test_optimal_offset_rejects_an_unrepresentable_float_result():
    with pytest.raises(ValueError, match="representable"):
        LogisticQuoteModel(alpha=0.0, beta=1e-320).optimal_offset()


@pytest.mark.parametrize("slope", [-5.0, -0.5, 0.0, 0.5, 5.0])
def test_inventory_cost_quote_matches_independent_optimization(slope):
    model = LogisticQuoteModel(alpha=2, beta=1.5)
    reference = minimize_scalar(
        lambda offset: -(offset - slope) / (1 + math.exp(2 + 1.5 * offset)),
        bounds=(slope, slope + (max(0, -2 - 1.5 * slope) + 30) / 1.5),
        method="bounded",
        options={"xatol": 1e-11},
    )

    optimum = model.optimal_offset(slope)

    assert reference.success
    assert optimum == pytest.approx(reference.x, abs=1e-7)
    assert model.hamiltonian(slope) == pytest.approx(-reference.fun, rel=1e-10)
    assert model.hamiltonian(slope) == pytest.approx(
        (optimum - slope) * model.fill_probability(optimum)
    )


def test_quote_and_hamiltonian_support_inventory_grid_arrays():
    model = LogisticQuoteModel(alpha=-2, beta=1)
    slopes = np.array([-1.0, 0.0, 1.0])

    np.testing.assert_allclose(
        model.optimal_offset(slopes), [model.optimal_offset(p) for p in slopes]
    )
    np.testing.assert_allclose(model.hamiltonian(slopes), [model.hamiltonian(p) for p in slopes])
    assert model.optimal_offset(0) == model.optimal_offset() == 2
    assert model.hamiltonian(0) == 1


@pytest.mark.parametrize("slope", [-1e3, -1e12, -1e20])
def test_large_negative_slope_avoids_cancellation_in_the_optimal_quote(slope):
    model = LogisticQuoteModel(0, 1)
    offset = model.optimal_offset(slope)
    omega = model.hamiltonian(slope)
    assert offset == pytest.approx(-math.log(omega), abs=1e-12)
    assert (offset - slope) * model.fill_probability(offset) == pytest.approx(omega, rel=1e-13)


@pytest.mark.parametrize("slope", [math.nan, math.inf, -math.inf])
def test_quote_and_hamiltonian_reject_nonfinite_value_slopes(slope):
    model = LogisticQuoteModel(0, 1)
    with pytest.raises(ValueError, match="slope"):
        model.optimal_offset(slope)
    with pytest.raises(ValueError, match="slope"):
        model.hamiltonian(slope)


@pytest.mark.parametrize("slope", [-2.0, 0.0, 2.0])
def test_hamiltonian_derivatives_match_independent_finite_differences(slope):
    model = LogisticQuoteModel(2, 1.5)
    first, second = model.hamiltonian_derivatives(slope)
    h = 1e-4
    center = model.hamiltonian(slope)
    left, right = model.hamiltonian(slope - h), model.hamiltonian(slope + h)
    assert first == pytest.approx((right - left) / (2 * h), rel=1e-7)
    assert second == pytest.approx((right - 2 * center + left) / h**2, rel=1e-6)
    assert first < 0 < second


def test_hamiltonian_derivatives_have_exact_hand_case_and_vector_support():
    model = LogisticQuoteModel(-2, 1)
    assert model.hamiltonian_derivatives(0) == (-0.5, 0.125)
    slopes = np.array([-1, 0, 1])
    first, second = model.hamiltonian_derivatives(slopes)
    np.testing.assert_allclose(first, [model.hamiltonian_derivatives(p)[0] for p in slopes])
    np.testing.assert_allclose(second, [model.hamiltonian_derivatives(p)[1] for p in slopes])
