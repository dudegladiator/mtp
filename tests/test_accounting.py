import math

import pytest

from mtp.accounting import DealerState, execute_trade, inventory_change


@pytest.mark.parametrize(
    "side, expected_inventory, expected_cash",
    [("bid", 10.0, 2001.0), ("ask", -10.0, 4001.0)],
)
def test_trade_matches_the_model_contract(side, expected_inventory, expected_cash):
    state = execute_trade(
        DealerState(inventory=0, cash=3000),
        side=side,
        size=10,
        reference_price=100,
        offset=0.1,
    )

    assert state.inventory == expected_inventory
    assert state.cash == pytest.approx(expected_cash)
    assert state.wealth(100) == pytest.approx(3001)


def test_execution_cost_is_charged_once_per_filled_unit():
    state = execute_trade(
        DealerState(inventory=0, cash=3000),
        side="bid",
        size=10,
        reference_price=100,
        offset=0.1,
        cost_per_unit=0.02,
    )

    assert state.cash == pytest.approx(2000.8)
    assert state.wealth(100) == pytest.approx(3000.8)


def test_round_trip_pnl_reconciles_spreads_and_costs():
    state = DealerState(inventory=0, cash=3000)
    for side in ["bid", "ask"]:
        state = execute_trade(
            state, side=side, size=10, reference_price=100, offset=0.1, cost_per_unit=0.02
        )

    assert state.inventory == 0
    assert state.cash - 3000 == pytest.approx(2 - 0.4)


@pytest.mark.parametrize("side, quantity", [("bid", 5), ("ask", -5)])
def test_inventory_change_uses_dealer_sides(side, quantity):
    assert inventory_change(side, 5) == quantity


@pytest.mark.parametrize(
    "overrides",
    [{"side": "buy"}, {"size": 0}, {"cost_per_unit": -1}, {"offset": math.nan}],
)
def test_trade_rejects_invalid_inputs(overrides):
    arguments = dict(side="bid", size=1, reference_price=100, offset=0.5, cost_per_unit=0)
    arguments.update(overrides)

    with pytest.raises(ValueError):
        execute_trade(DealerState(0, 0), **arguments)


@pytest.mark.parametrize("inventory, cash", [(math.nan, 0), (math.inf, 0), (0, math.nan)])
def test_dealer_state_requires_finite_balances(inventory, cash):
    with pytest.raises(ValueError):
        DealerState(inventory, cash)


def test_marked_wealth_rejects_unrepresentable_values():
    with pytest.raises(ValueError, match="wealth"):
        DealerState(1e308, 0).wealth(1e308)


def test_integer_quantity_is_preserved_when_the_initial_position_is_a_large_float():
    state = execute_trade(DealerState(1e20, 0), side="bid", size=1, reference_price=0, offset=0)

    assert state.inventory == 100000000000000000001
