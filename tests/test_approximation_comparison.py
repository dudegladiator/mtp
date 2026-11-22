from dataclasses import replace

import numpy as np
import pytest

from mtp.approximation_comparison import compare_solutions
from mtp.events import Flow, MarketConfig, SizeBucket
from mtp.forward import evaluate_policy
from mtp.inventory_control import ControlConfig, solve_inventory
from mtp.policies import InventoryPolicy
from mtp.quadratic_control import solve_quadratic


def test_exact_no_arrival_values_have_zero_error_and_no_execution_weighted_quote_error():
    from mtp.simulation import DealerConfig

    market = MarketConfig((SizeBucket(1, 0),), (Flow("standard", 1),), drift=0.2)
    config = ControlConfig(2, risk_aversion=0.3, time_steps=40)
    reference = solve_inventory(market, config)
    quadratic = solve_quadratic(market, config)
    law = evaluate_policy(market, InventoryPolicy(reference), DealerConfig(2), risk_aversion=0.3)
    result = compare_solutions(reference, quadratic, law)
    assert result["max_value_error"] < 1e-12
    assert result["uniform_value_rmse"] < 1e-12
    assert result["occupied_value_rmse"] < 1e-12
    assert result["max_quote_error"] < 1e-12
    assert result["occupied_quote_rmse"] is None
    shifted = quadratic.coefficients.copy()
    shifted[:, 2] += 1
    shifted_result = compare_solutions(reference, replace(quadratic, coefficients=shifted), law)
    assert shifted_result["max_value_error"] == pytest.approx(1)
    assert shifted_result["uniform_value_rmse"] == pytest.approx(1)
    assert shifted_result["occupied_value_rmse"] == pytest.approx(1)
    assert shifted_result["max_quote_error"] < 1e-12


def test_comparison_regions_weighting_and_configuration_parity():
    from mtp.simulation import DealerConfig

    market = MarketConfig((SizeBucket(1, 2),), (Flow("standard", 1),))
    config = ControlConfig(2, risk_aversion=0.3, time_steps=80)
    reference = solve_inventory(market, config)
    quadratic = solve_quadratic(market, config)
    law = evaluate_policy(market, InventoryPolicy(reference), DealerConfig(2), risk_aversion=0.3)
    result = compare_solutions(reference, quadratic, law)
    for key in (
        "uniform_quote_rmse",
        "occupied_quote_rmse",
        "max_quote_error_interior",
        "max_quote_error_boundary",
        "max_quote_error_late",
    ):
        assert np.isfinite(result[key]) and 0 <= result[key] <= result["max_quote_error"] + 1e-12
    query = result["worst_quote"]
    assert abs(quadratic.quote(**query) - reference.quote(**query)) == pytest.approx(
        result["max_quote_error"]
    )
    with pytest.raises(ValueError, match="configuration"):
        compare_solutions(
            reference, replace(quadratic, config=replace(config, inventory_limit=4)), law
        )
    finer_reference = solve_inventory(market, replace(config, inventory_step=0.5))
    finer_law = evaluate_policy(
        market,
        InventoryPolicy(finer_reference),
        DealerConfig(2),
        risk_aversion=0.3,
        inventory_step=0.5,
    )
    with pytest.raises(ValueError, match="configuration"):
        compare_solutions(reference, quadratic, finer_law)
