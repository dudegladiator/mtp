import csv
import json
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest
from scipy.optimize import minimize_scalar

from mtp.exponential_control import ExponentialConfig, solve_exponential


def test_exponential_quote_matches_independent_scalar_optimization():
    config = ExponentialConfig(
        arrival_scale=2,
        decay=3,
        size=1,
        inventory_limit=2,
        volatility=0,
        risk_aversion=0,
        horizon=1,
    )
    for slope in (-0.5, 0, 0.5):
        optimum = minimize_scalar(
            lambda offset: -2 * np.exp(-3 * offset) * (offset - slope),
            bounds=(slope, slope + 5),
            method="bounded",
            options={"xatol": 1e-12},
        )
        assert optimum.success
        assert config.optimal_offset(slope) == pytest.approx(optimum.x, abs=1e-7)
        assert config.hamiltonian(slope) == pytest.approx(-optimum.fun, rel=1e-10)


def test_no_arrivals_solution_terminal_condition_and_symmetry():
    config = ExponentialConfig(
        arrival_scale=0,
        decay=3,
        size=2,
        inventory_limit=4,
        volatility=0.5,
        risk_aversion=0.2,
        horizon=1,
        terminal_cost_per_unit=0.1,
    )
    solution = solve_exponential(config)
    expected = (
        -0.1 * abs(solution.inventories)
        - (1 - solution.times[:, None]) * 0.025 * solution.inventories**2
    )
    np.testing.assert_allclose(solution.values, expected, atol=1e-12)
    actual = solve_exponential(replace(config, arrival_scale=2))
    np.testing.assert_allclose(actual.values, actual.values[:, ::-1], atol=1e-10)
    assert actual.bid_offsets[0, 2] == pytest.approx(actual.ask_offsets[0, 2])
    assert np.isnan(actual.bid_offsets[:, -1]).all()
    assert np.isnan(actual.ask_offsets[:, 0]).all()


def test_large_integer_notionals_match_float_inputs_without_squared_inventory_overflow():
    config = ExponentialConfig(0, 1, 1_000_000_000, 4_000_000_000, 1e-5, 1e-6, 1)
    integer_solution = solve_exponential(config)
    float_solution = solve_exponential(replace(config, size=float(config.size)))
    np.testing.assert_allclose(integer_solution.values, float_solution.values, atol=1e-10)
    assert integer_solution.values[0, -1] == pytest.approx(-800)


@pytest.mark.parametrize(
    "changes",
    [{"decay": 0}, {"size": 0}, {"inventory_limit": 3}, {"arrival_scale": -1}, {"horizon": 0}],
)
def test_invalid_exponential_parameters_are_rejected(changes):
    with pytest.raises(ValueError):
        ExponentialConfig(
            **dict(
                arrival_scale=2,
                decay=3,
                size=2,
                inventory_limit=4,
                volatility=1,
                risk_aversion=0.2,
                horizon=1,
            )
            | changes
        )


def test_published_model_b_circles_match_within_declared_graphical_uncertainty():
    config = ExponentialConfig(**json.loads(Path("configs/gueant-2017.json").read_text()))
    solution = solve_exponential(config)
    with Path("data/gueant-2017/model-b-markers.csv").open() as stream:
        rows = list(csv.DictReader(stream))
    assert len(rows) == 16
    for row in rows:
        index = int(row["inventory_lots"]) + 4
        values = solution.bid_offsets if row["side"] == "bid" else solution.ask_offsets
        assert abs(values[0, index] - float(row["offset"])) < float(row["uncertainty"])
