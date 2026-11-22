import math

import pytest

from mtp.events import RFQ, EventTape, Flow, MarketConfig, Opportunity, SizeBucket
from mtp.policies import FixedSpread, static_quote
from mtp.quotes import LogisticQuoteModel
from mtp.simulation import DealerConfig, run_simulation


def tape(requests=(), *, terminal_price=100, cost=0, model=None, initial_price=100):
    market = MarketConfig(
        sizes=tuple(SizeBucket(size, 1, model or LogisticQuoteModel(0, 1)) for size in (1, 5, 10)),
        flows=(Flow("standard", 1, cost),),
        initial_price=initial_price,
        volatility=0,
    )
    events = tuple(
        Opportunity(RFQ(t, side, size, "standard", price), draw)
        for t, side, size, price, draw in requests
    )
    return EventTape(market, 0, events, terminal_price)


def test_hand_worked_round_trip_reconciles_spread_and_price_pnl():
    events = tape([(0.25, "bid", 10, 100, 0), (0.5, "ask", 10, 101, 0)], terminal_price=102)
    result = run_simulation(events, FixedSpread(0.1), DealerConfig(20, initial_cash=3000))
    summary = result.summary()

    assert result.ledger[1].state.inventory == 10
    assert result.ledger[1].state.cash == pytest.approx(2001)
    assert result.ledger[-1].state.inventory == 0
    assert result.ledger[-1].state.cash == pytest.approx(3012)
    assert summary["pnl"] == pytest.approx(12)
    assert summary["spread_revenue"] == pytest.approx(2)
    assert summary["price_pnl"] == pytest.approx(10)
    assert summary["inventory_exposure"] == pytest.approx(25)
    assert summary["pnl_reconciliation_error"] == pytest.approx(0, abs=1e-10)


def test_cost_and_terminal_charge_are_each_applied_once():
    events = tape([(0.5, "bid", 10, 100, 0)], terminal_price=101, cost=0.02)
    result = run_simulation(
        events, FixedSpread(0.1), DealerConfig(20, initial_cash=3000, terminal_cost_per_unit=0.1)
    )
    summary = result.summary()

    assert summary["flow_cost"] == pytest.approx(0.2)
    assert summary["terminal_cost"] == pytest.approx(1)
    assert summary["terminal_marked_wealth"] == pytest.approx(3010.8)
    assert summary["pnl"] == pytest.approx(9.8)
    assert result.ledger[-1].time == 1
    assert result.ledger[-1].reference_price == 101
    assert result.ledger[-1].inventory_exposure == pytest.approx(50)


def test_blocked_and_unfilled_requests_stay_in_the_service_denominator():
    events = tape([(0.2, "bid", 5, 100, 0), (0.4, "bid", 1, 100, 0), (0.6, "ask", 5, 100, 0.99)])
    result = run_simulation(events, FixedSpread(0.1), DealerConfig(5))
    summary = result.summary()

    assert [entry.outcome for entry in result.ledger] == [
        "initial",
        "filled",
        "inventory_blocked",
        "not_filled",
        "terminal",
    ]
    assert result.ledger[2].fill_probability == 0
    assert result.ledger[2].offset is None
    assert summary["opportunities"] == 3
    assert summary["fills"] == 1
    assert summary["inventory_blocked"] == 1
    assert summary["requested_volume"] == 11
    assert summary["filled_volume"] == 5
    assert summary["size_weighted_hit_ratio"] == pytest.approx(5 / 11)
    assert summary["event_hit_ratio"] == pytest.approx(1 / 3)
    assert summary["by_flow"]["standard"]["size_weighted_hit_ratio"] == pytest.approx(5 / 11)


def test_empty_tape_marks_initial_inventory_and_reports_undefined_hit_ratios():
    events = tape(terminal_price=103)
    result = run_simulation(
        events,
        FixedSpread(0.5),
        DealerConfig(5, initial_inventory=2, initial_cash=100, terminal_cost_per_unit=0.5),
    )
    summary = result.summary()

    assert len(result.ledger) == 2
    assert summary["pnl"] == pytest.approx(5)
    assert summary["price_pnl"] == pytest.approx(6)
    assert summary["inventory_exposure"] == pytest.approx(4)
    assert summary["size_weighted_hit_ratio"] is None
    assert summary["event_hit_ratio"] is None
    assert summary["by_flow"]["standard"]["size_weighted_hit_ratio"] is None


def test_replay_exposes_only_current_state_and_preserves_the_tape():
    events = tape([(0.2, "bid", 5, 100, 0), (0.5, "ask", 5, 100, 0)])
    observed = []

    def policy(context):
        observed.append((context.request, context.state.inventory))
        assert not hasattr(context, "fill_draw")
        assert not hasattr(context.request, "fill_draw")
        assert not hasattr(context, "terminal_price")
        return 0.1

    first = run_simulation(events, policy, DealerConfig(10))
    assert observed == [(events.opportunities[0].request, 0), (events.opportunities[1].request, 5)]
    assert first == run_simulation(events, FixedSpread(0.1), DealerConfig(10))
    assert first.tape is events


def test_different_policies_reuse_the_same_execution_draw():
    events = tape([(0.5, "bid", 1, 100, 0.3)])
    fixed = run_simulation(events, FixedSpread(0.1), DealerConfig(10))
    static = run_simulation(events, static_quote, DealerConfig(10))

    assert fixed.summary()["fills"] == 1
    assert static.summary()["fills"] == 0
    assert fixed.ledger[1].opportunity is static.ledger[1].opportunity


@pytest.mark.parametrize("alpha, draw, fills", [(1000, 0, 0), (-1000, 0.999, 1)])
def test_execution_uses_a_strict_probability_threshold(alpha, draw, fills):
    events = tape([(0.5, "bid", 1, 100, draw)], model=LogisticQuoteModel(alpha, 1))
    result = run_simulation(events, FixedSpread(0), DealerConfig(5))

    assert result.summary()["fills"] == fills


@pytest.mark.parametrize(
    "arguments",
    [
        {"inventory_limit": -1},
        {"inventory_limit": 1, "initial_inventory": 2},
        {"inventory_limit": 1, "terminal_cost_per_unit": -1},
    ],
)
def test_dealer_configuration_rejects_inconsistent_limits_or_costs(arguments):
    with pytest.raises(ValueError):
        DealerConfig(**arguments)


def test_nonfinite_policy_offset_is_rejected():
    with pytest.raises(ValueError, match="offset"):
        run_simulation(tape([(0.5, "bid", 1, 100, 0)]), lambda _: math.nan, DealerConfig(5))


def test_unrepresentable_quote_price_is_rejected_before_any_trade():
    events = tape([(0.5, "ask", 1, 1.7e308, 0)], initial_price=1.7e308, terminal_price=1.7e308)
    with pytest.raises(ValueError, match="quote price"):
        run_simulation(events, FixedSpread(1e307), DealerConfig(5))


@pytest.mark.parametrize("side, initial", [("bid", 0.1), ("ask", -0.1)])
@pytest.mark.parametrize("size, fills", [(0.2, 1), (0.21, 0)])
def test_fractional_inventory_limits_accept_exact_fills_and_block_real_overshoots(
    side, initial, size, fills
):
    market = MarketConfig(sizes=(SizeBucket(size, 0),), flows=(Flow("standard", 1),))
    events = EventTape(market, 0, (Opportunity(RFQ(0.5, side, size, "standard", 100), 0),), 100)

    result = run_simulation(
        events, FixedSpread(0.1), DealerConfig(0.3, initial_inventory=initial, initial_cash=100)
    )

    assert result.summary()["fills"] == fills
    expected = (0.3 if side == "bid" else -0.3) if fills else initial
    assert result.ledger[-1].state.inventory == expected
    assert abs(result.ledger[-1].state.inventory) <= 0.3
    assert result.summary()["pnl_reconciliation_error"] == pytest.approx(0, abs=1e-12)


def test_repeated_decimal_fills_reach_the_limit_without_accumulating_position_error():
    market = MarketConfig(sizes=(SizeBucket(0.01, 0),), flows=(Flow("standard", 1),))
    events = tuple(
        Opportunity(RFQ(i / 101, "bid", 0.01, "standard", 100), 0) for i in range(1, 101)
    )
    result = run_simulation(EventTape(market, 0, events, 100), FixedSpread(0), DealerConfig(1))

    assert result.summary()["fills"] == 100
    assert result.ledger[-1].state.inventory == 1


def test_one_unit_cannot_bypass_a_large_integer_inventory_limit():
    result = run_simulation(
        tape([(0.5, "bid", 1, 100, 0)]),
        FixedSpread(0),
        DealerConfig(1e20, initial_inventory=1e20),
    )

    assert result.summary()["fills"] == 0
    assert result.summary()["inventory_blocked"] == 1


def test_objective_subtracts_inventory_risk_once():
    from mtp.events import EventTape, Flow, MarketConfig, SizeBucket

    market = MarketConfig((SizeBucket(1, 0),), (Flow("standard", 1),), volatility=2)
    tape = EventTape(market, 0, (), 100)
    result = run_simulation(
        tape, FixedSpread(1), DealerConfig(4, initial_inventory=2, terminal_cost_per_unit=0.3)
    )
    summary = result.summary(risk_aversion=0.5)
    assert summary["inventory_risk_cost"] == 4
    assert summary["pnl"] == pytest.approx(-0.6)
    assert summary["objective"] == pytest.approx(-4.6)
    assert result.summary()["objective"] == summary["pnl"]
    for risk in (-1, float("nan"), float("inf")):
        with pytest.raises(ValueError, match="risk aversion"):
            result.summary(risk_aversion=risk)
