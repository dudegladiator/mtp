from dataclasses import replace

import pytest

from mtp.accounting import DealerState
from mtp.events import RFQ, Flow, MarketConfig, SizeBucket, generate_tape
from mtp.inventory_control import ControlConfig, solve_inventory
from mtp.policies import FixedSpread, InventoryPolicy, QuadraticPolicy, QuoteContext, static_quote
from mtp.quadratic_control import solve_quadratic
from mtp.quotes import LogisticQuoteModel
from mtp.simulation import DealerConfig, run_simulation


def context():
    return QuoteContext(
        request=RFQ(0.5, "bid", 5, "standard", 100),
        state=DealerState(0, 0),
        horizon=1,
        fill_model=LogisticQuoteModel(-2, 1),
    )


def test_fixed_spread_returns_the_configured_offset():
    assert FixedSpread(0.25)(context()) == 0.25


def test_static_quote_reuses_the_exact_single_request_solution():
    assert static_quote(context()) == pytest.approx(2)
    assert static_quote(replace(context(), state=DealerState(20, -2000))) == pytest.approx(2)


def test_policy_context_contains_no_execution_draw_or_future_prices():
    current = context()

    assert not hasattr(current, "fill_draw")
    assert not hasattr(current.request, "fill_draw")
    assert not hasattr(current, "terminal_price")
    assert not hasattr(current, "opportunities")


def test_fixed_spread_rejects_nonfinite_offsets():
    with pytest.raises(ValueError):
        FixedSpread(float("nan"))


def test_inventory_policy_uses_only_current_information_and_reconciles_replay():
    market = MarketConfig((SizeBucket(5, 4, LogisticQuoteModel(-2, 1)),), (Flow("standard", 1),))
    solution = solve_inventory(market, ControlConfig(20, inventory_step=5))
    policy = InventoryPolicy(solution)
    assert policy(context()) == solution.quote(0.5, 0, "bid", 5, "standard")
    result = run_simulation(generate_tape(market, 42), policy, DealerConfig(20))
    assert result.summary()["pnl_reconciliation_error"] == pytest.approx(0, abs=1e-10)
    with pytest.raises(ValueError, match="horizon"):
        policy(replace(context(), horizon=2))
    with pytest.raises(ValueError, match="fill model"):
        policy(replace(context(), fill_model=LogisticQuoteModel(1, 1)))


def test_quadratic_policy_reuses_quote_contract_and_replay_accounting():
    market = MarketConfig((SizeBucket(5, 4, LogisticQuoteModel(-2, 1)),), (Flow("standard", 1),))
    solution = solve_quadratic(market, ControlConfig(20, inventory_step=5))
    policy = QuadraticPolicy(solution)
    assert policy(context()) == solution.quote(0.5, 0, "bid", 5, "standard")
    result = run_simulation(generate_tape(market, 42), policy, DealerConfig(20))
    assert result.summary()["pnl_reconciliation_error"] == pytest.approx(0, abs=1e-10)
    with pytest.raises(ValueError, match="horizon"):
        policy(replace(context(), horizon=2))
    with pytest.raises(ValueError, match="fill model"):
        policy(replace(context(), fill_model=LogisticQuoteModel(1, 1)))
