from dataclasses import replace

import numpy as np
import pytest

from mtp.events import Flow, MarketConfig, SizeBucket
from mtp.inventory_control import ControlConfig
from mtp.quadratic_control import solve_quadratic
from mtp.two_asset import TwoAssetConfig, TwoAssetMarket
from mtp.two_asset_quadratic import solve_two_asset_quadratic


def market(correlation=0.5, rate=2, **kwargs):
    asset = MarketConfig(
        (SizeBucket(1, rate), SizeBucket(2, rate / 2)),
        (Flow("free", 0.4), Flow("costly", 0.6, 0.1)),
        **kwargs,
    )
    return TwoAssetMarket((asset, replace(asset, volatility=0.7)), correlation)


def test_matrix_coefficients_reduce_to_independent_single_bond_solutions():
    model = market(0, drift=0.1)
    config = TwoAssetConfig((4, 4), risk_aversion=0.3, time_steps=80)
    result = solve_two_asset_quadratic(model, config)
    independent = [
        solve_quadratic(a, ControlConfig(4, risk_aversion=0.3, time_steps=80)) for a in model.assets
    ]
    np.testing.assert_allclose(result.a[:, 0, 1], 0, atol=1e-14)
    for asset in (0, 1):
        np.testing.assert_allclose(
            result.a[:, asset, asset], independent[asset].coefficients[:, 0], atol=1e-10
        )
        np.testing.assert_allclose(
            result.b[:, asset], independent[asset].coefficients[:, 1], atol=1e-10
        )
    np.testing.assert_allclose(result.c, sum(s.coefficients[:, 2] for s in independent), atol=1e-9)
    assert result.quote(0.37, (1, -2), 0, "bid", 1, "costly") == pytest.approx(
        independent[0].quote(0.37, 1, "bid", 1, "costly"), abs=1e-10
    )


def test_no_arrivals_analytic_matrix_and_exact_finite_difference_quotes():
    model = market(rate=0, drift=0.2)
    config = TwoAssetConfig((4, 4), risk_aversion=0.3, time_steps=80)
    result = solve_two_asset_quadratic(model, config)
    for time in (0, 0.37, 1):
        q = np.array([1, -2])
        expected = (1 - time) * (np.array([0.2, 0.2]) @ q - 0.15 * q @ model.covariance @ q)
        assert result.value_at(time, q) == pytest.approx(expected, abs=1e-10)
        for asset in (0, 1):
            for side, sign in (("bid", 1), ("ask", -1)):
                after = q.copy()
                after[asset] += sign
                slope = 0.1 + result.value_at(time, q) - result.value_at(time, after)
                expected_quote = model.assets[asset].sizes[0].fill_model.optimal_offset(slope)
                assert result.quote(time, q, asset, side, 1, "costly") == pytest.approx(
                    expected_quote
                )


def test_matrix_ode_satisfies_independently_assembled_expanded_hjb():
    model = market(drift=0.1)
    gamma = 0.3
    result = solve_two_asset_quadratic(
        model, TwoAssetConfig((4, 4), risk_aversion=gamma, time_steps=2000)
    )
    t, h = 0.5, 0.0005
    for q in (np.array([-1.0, 2.0]), np.array([0.0, 0.0]), np.array([2.0, -1.0])):
        derivative = (result.value_at(t + h, q) - result.value_at(t - h, q)) / (2 * h)
        rhs = np.array([0.1, 0.1]) @ q - gamma / 2 * q @ model.covariance @ q
        for asset, specification in enumerate(model.assets):
            for bucket in specification.sizes:
                for flow in specification.flows:
                    cost = flow.cost_per_unit
                    first, second = bucket.fill_model.hamiltonian_derivatives(cost)
                    for sign in (-1, 1):
                        after = q.copy()
                        after[asset] += sign * bucket.size
                        slope = (result.value_at(t, q) - result.value_at(t, after)) / bucket.size
                        rhs += (
                            bucket.rate_per_side
                            * flow.probability
                            * bucket.size
                            * (
                                bucket.fill_model.hamiltonian(cost)
                                + first * slope
                                + second * slope * slope / 2
                            )
                        )
        assert -derivative == pytest.approx(rhs, rel=2e-6, abs=1e-7)


@pytest.mark.parametrize("correlation", [-1, -0.5, 0, 0.5, 1])
def test_covariance_symmetry_psd_and_cross_inventory_skew(correlation):
    model = market(correlation)
    result = solve_two_asset_quadratic(model, TwoAssetConfig((4, 4), risk_aversion=0.3))
    np.testing.assert_allclose(result.a, result.a.transpose(0, 2, 1), atol=1e-12)
    assert np.linalg.eigvalsh(result.a).min() >= -1e-12
    difference = result.quote(0, (0, 2), 0, "bid", 1, "free") - result.quote(
        0, (0, -2), 0, "bid", 1, "free"
    )
    assert difference * correlation >= -1e-12
    if correlation:
        assert abs(difference) > 0.01
    np.testing.assert_array_equal(result.a[-1], 0)
    np.testing.assert_array_equal(result.b[-1], 0)
    assert result.c[-1] == 0
    for array in (result.times, result.a, result.b, result.c):
        with pytest.raises(ValueError):
            array.setflags(write=True)
    with pytest.raises(ValueError, match="limit"):
        result.quote(0, (4, 0), 0, "bid", 1, "free")


def test_lot_scaling_preserves_physical_values_and_quotes():
    model = market(drift=0.1)
    config = TwoAssetConfig((4, 4), risk_aversion=0.3, time_steps=80)
    original = solve_two_asset_quadratic(model, config)
    scale = 6250
    assets = tuple(
        replace(
            a,
            sizes=tuple(replace(b, size=b.size * scale) for b in a.sizes),
            drift=a.drift / scale,
            volatility=a.volatility / scale,
        )
        for a in model.assets
    )
    # Preserve currency rewards and event rates while changing quantity and price units.
    from mtp.quotes import LogisticQuoteModel

    assets = tuple(
        replace(
            a,
            sizes=tuple(
                replace(
                    b,
                    fill_model=LogisticQuoteModel(b.fill_model.alpha, b.fill_model.beta * scale),
                )
                for b in a.sizes
            ),
            flows=tuple(replace(f, cost_per_unit=f.cost_per_unit / scale) for f in a.flows),
        )
        for a in assets
    )
    scaled = solve_two_asset_quadratic(
        TwoAssetMarket(assets, model.correlation),
        TwoAssetConfig((4 * scale, 4 * scale), (scale, scale), 0.3, 80),
    )
    assert scaled.value_at(0.37, (scale, -2 * scale)) == pytest.approx(
        original.value_at(0.37, (1, -2)), abs=1e-9
    )
    assert scaled.quote(
        0.37, (scale, -2 * scale), 0, "bid", scale, "costly"
    ) * scale == pytest.approx(original.quote(0.37, (1, -2), 0, "bid", 1, "costly"), abs=1e-9)
