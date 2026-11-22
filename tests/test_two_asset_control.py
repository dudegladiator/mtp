from dataclasses import replace

import numpy as np
import pytest
from scipy.integrate import solve_ivp

from mtp.events import Flow, MarketConfig, SizeBucket
from mtp.inventory_control import ControlConfig, solve_inventory
from mtp.two_asset import TwoAssetConfig, TwoAssetMarket
from mtp.two_asset_control import solve_two_asset


def market(rate=2, correlation=0.5, **kwargs):
    asset = MarketConfig((SizeBucket(1, rate),), (Flow("standard", 1),), **kwargs)
    return TwoAssetMarket((asset, replace(asset, volatility=0.7)), correlation)


def test_no_arrivals_matches_covariance_risk_and_drift_at_every_point():
    model = market(0, drift=0.2)
    config = TwoAssetConfig((2, 3), (1, 1), 0.3, 10)
    result = solve_two_asset(model, config)
    for time in result.times:
        for q in ((-2, 3), (0, 0), (1, -2)):
            expected = (1 - time) * (
                np.array([0.2, 0.2]) @ q - 0.15 * np.array(q) @ model.covariance @ q
            )
            assert result.value_at(time, q) == pytest.approx(expected, abs=1e-12)
    np.testing.assert_array_equal(result.values[-1], 0)
    assert result.values.shape == (11, 5, 7)


def test_diagonal_covariance_matches_sum_of_single_bond_references_under_refinement():
    model = market(correlation=0)
    result = solve_two_asset(model, TwoAssetConfig((2, 2), (1, 1), 0.3, 200))
    independent = [
        solve_inventory(asset, ControlConfig(2, risk_aversion=0.3, time_steps=2000))
        for asset in model.assets
    ]
    expected = independent[0].values[0, :, None] + independent[1].values[0, None, :]
    np.testing.assert_allclose(result.values[0], expected, atol=0.001)
    # The second inventory must not affect the first asset's quote in the separable case.
    assert result.quote(0, (0, -2), 0, "bid", 1, "standard") == pytest.approx(
        result.quote(0, (0, 2), 0, "bid", 1, "standard"), abs=1e-10
    )


def test_reference_converges_to_independently_assembled_continuous_time_hjb():
    model = market()
    config = TwoAssetConfig((1, 1), (1, 1), 0.4, 40)
    q = np.array([(a, b) for a in (-1, 0, 1) for b in (-1, 0, 1)])

    def rhs(time, values):
        derivative = -0.2 * np.einsum("ni,ij,nj->n", q, model.covariance, q)
        for index, position in enumerate(q):
            for asset, specification in enumerate(model.assets):
                for sign in (-1, 1):
                    target = position.copy()
                    target[asset] += sign
                    matches = np.flatnonzero(np.all(q == target, axis=1))
                    if len(matches):
                        slope = values[index] - values[matches[0]]
                        fill = specification.sizes[0].fill_model
                        delta = fill.optimal_offset(slope)
                        derivative[index] += 2 * fill.fill_probability(delta) * (delta - slope)
        return derivative

    independent = solve_ivp(rhs, (0, 1), np.zeros(9), rtol=1e-11, atol=1e-13)
    errors = []
    for steps in (40, 80):
        result = solve_two_asset(model, replace(config, time_steps=steps))
        errors.append(np.max(abs(result.values[0].ravel() - independent.y[:, -1])))
        assert result.max_scaled_residual <= 1
    assert errors[1] < 0.6 * errors[0]
    assert errors[1] < 0.003


def test_reference_covariance_mirror_boundaries_and_immutable_arrays():
    positive = solve_two_asset(market(), TwoAssetConfig((2, 2), (1, 1), 0.3, 40))
    negative = solve_two_asset(market(correlation=-0.5), positive.config)
    np.testing.assert_allclose(positive.values, negative.values[:, :, ::-1], atol=1e-10)
    assert positive.quote(0, (0, 1), 0, "bid", 1, "standard") > positive.quote(
        0, (0, -1), 0, "bid", 1, "standard"
    )
    for args, message in (
        ((0, (2, 0), 0, "bid", 1, "standard"), "limit"),
        ((0, (0.5, 0), 0, "bid", 1, "standard"), "align"),
        ((0, (0, 0), 2, "bid", 1, "standard"), "asset"),
        ((0, (0, 0), 0, "bad", 1, "standard"), "side"),
    ):
        with pytest.raises(ValueError, match=message):
            positive.quote(*args)
    for array in (positive.times, positive.values, *positive.inventories):
        with pytest.raises(ValueError):
            array.setflags(write=True)
    with pytest.raises(ValueError, match="time"):
        positive.value_at(-1, (0, 0))


@pytest.mark.parametrize("correlation", [-1, 0, 1])
def test_semidefinite_covariance_is_supported(correlation):
    model = market(correlation=correlation)
    assert np.linalg.eigvalsh(model.covariance).min() >= -1e-14
    assert np.all(np.isfinite(solve_two_asset(model, TwoAssetConfig((1, 1))).values))


def test_model_and_solver_reject_incompatible_inputs():
    model = market()
    with pytest.raises(ValueError, match="correlation"):
        replace(model, correlation=1.01)
    with pytest.raises(ValueError, match="two"):
        TwoAssetMarket(model.assets[:1], 0)
    with pytest.raises(ValueError, match="horizon"):
        replace(model, assets=(model.assets[0], replace(model.assets[1], horizon=2)))
    with pytest.raises(ValueError, match="align"):
        TwoAssetConfig((1.5, 1))
    with pytest.raises(ValueError, match="tolerance"):
        solve_two_asset(model, TwoAssetConfig((1, 1)), atol=0)
    with pytest.raises(ValueError, match="converg"):
        solve_two_asset(model, TwoAssetConfig((1, 1), time_steps=1), max_iterations=1)
