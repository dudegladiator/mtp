from dataclasses import replace

import numpy as np
import pytest

from mtp.events import Flow, MarketConfig, SizeBucket
from mtp.two_asset import TwoAssetConfig, TwoAssetMarket
from mtp.two_asset_comparison import compare_two_asset, quote_slices
from mtp.two_asset_control import solve_two_asset
from mtp.two_asset_quadratic import solve_two_asset_quadratic


def test_exact_values_and_constant_shift_errors_with_admissible_slice_quotes():
    asset = MarketConfig((SizeBucket(1, 0),), (Flow("standard", 1),), drift=0.1)
    market = TwoAssetMarket((asset, asset), 0.5)
    config = TwoAssetConfig((2, 2), risk_aversion=0.3, time_steps=20)
    reference = solve_two_asset(market, config)
    quadratic = solve_two_asset_quadratic(market, config)
    exact = compare_two_asset(reference, quadratic)
    assert exact["max_value_error"] < 1e-10
    assert exact["max_quote_error"] < 1e-10
    shifted = compare_two_asset(reference, replace(quadratic, c=quadratic.c + 1))
    assert shifted["max_value_error"] == pytest.approx(1)
    assert shifted["uniform_value_rmse"] == pytest.approx(1)
    assert shifted["max_quote_error"] < 1e-10
    rows = quote_slices(reference, quadratic)
    assert rows
    assert all(np.isfinite(row["quadratic_offset"]) for row in rows)
    assert all(row["inventory_1"] == 0 or row["inventory_2"] == 0 for row in rows)
    with pytest.raises(ValueError, match="configuration"):
        compare_two_asset(reference, replace(quadratic, config=replace(config, time_steps=40)))


def test_largest_error_query_matches_the_policy_quote_difference():
    asset = MarketConfig((SizeBucket(1, 2),), (Flow("standard", 1),))
    market = TwoAssetMarket((asset, asset), 0.5)
    config = TwoAssetConfig((2, 2), time_steps=20)
    reference, quadratic = (
        solve_two_asset(market, config),
        solve_two_asset_quadratic(market, config),
    )
    errors = compare_two_asset(reference, quadratic)
    query = errors["worst_quote"]
    assert abs(reference.quote(**query) - quadratic.quote(**query)) == pytest.approx(
        errors["max_quote_error"]
    )
