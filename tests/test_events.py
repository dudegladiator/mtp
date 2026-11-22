from dataclasses import replace

import numpy as np
import pytest

from mtp.events import (
    RFQ,
    EventTape,
    Flow,
    MarketConfig,
    Opportunity,
    SizeBucket,
    generate_tape,
)


def market(**overrides):
    values = dict(
        sizes=(SizeBucket(1, 20), SizeBucket(5, 20), SizeBucket(20, 20)),
        flows=(Flow("standard", 0.7, 0), Flow("costly", 0.3, 0.02)),
        horizon=1,
        initial_price=100,
        drift=0,
        volatility=1,
    )
    values.update(overrides)
    return MarketConfig(**values)


def test_same_configuration_and_seed_reproduce_the_entire_tape():
    first = generate_tape(market(), seed=2026)

    assert first == generate_tape(market(), seed=2026)
    assert first != generate_tape(market(), seed=2027)
    requests = [event.request for event in first.opportunities]
    assert [request.time for request in requests] == sorted(request.time for request in requests)
    assert all(0 <= request.time <= 1 for request in requests)
    assert {request.side for request in requests} == {"bid", "ask"}
    assert {request.flow for request in requests} == {"standard", "costly"}
    assert {request.size for request in requests} == {1, 5, 20}
    assert all(0 <= event.fill_draw < 1 for event in first.opportunities)


def test_zero_volatility_uses_actual_elapsed_time_including_the_terminal_interval():
    tape = generate_tape(market(horizon=0.5, drift=4, volatility=0), seed=7)

    for event in tape.opportunities:
        assert event.request.reference_price == pytest.approx(100 + 4 * event.request.time)
    assert tape.terminal_price == pytest.approx(102)


def test_price_changes_do_not_change_requests_or_execution_draws():
    first = generate_tape(market(volatility=0), seed=42)
    second = generate_tape(market(volatility=3), seed=42)

    assert len(first.opportunities) == len(second.opportunities)
    for a, b in zip(first.opportunities, second.opportunities):
        assert replace(a.request, reference_price=0) == replace(b.request, reference_price=0)
        assert a.fill_draw == b.fill_draw


def test_zero_opportunity_rate_still_generates_a_terminal_price():
    config = market(sizes=(SizeBucket(1, 0),), drift=2, volatility=0)
    tape = generate_tape(config, seed=0)

    assert tape.opportunities == ()
    assert tape.terminal_price == pytest.approx(102)


def test_poisson_count_has_the_declared_per_side_rate_and_time_units():
    config = market(sizes=(SizeBucket(1, 2), SizeBucket(5, 3)), horizon=0.5)
    counts = np.array([len(generate_tape(config, seed=i).opportunities) for i in range(1000)])

    # Two sides times five requests/day times half a day gives mean and variance five.
    assert abs(counts.mean() - 5) < 0.35
    assert 4 < counts.var() < 6


def test_brownian_terminal_variance_scales_with_horizon():
    config = market(sizes=(SizeBucket(1, 0),), horizon=0.25, drift=4, volatility=4)
    prices = np.array([generate_tape(config, seed=i).terminal_price for i in range(1000)])

    assert abs(prices.mean() - 101) < 0.3
    assert 3.2 < prices.var() < 4.8


@pytest.mark.parametrize(
    "construct",
    [
        lambda: market(horizon=0),
        lambda: market(volatility=-1),
        lambda: market(initial_price=float("nan")),
        lambda: SizeBucket(0, 1),
        lambda: SizeBucket(1, -1),
        lambda: Flow("costly", 1, -1),
        lambda: market(flows=(Flow("a", 0.2), Flow("b", 0.2))),
        lambda: market(flows=(Flow("a", 0.5), Flow("a", 0.5))),
    ],
)
def test_invalid_market_inputs_are_rejected(construct):
    with pytest.raises(ValueError):
        construct()


@pytest.mark.parametrize("times", [(0.5, 0.25), (0.5, 2)])
def test_tape_rejects_backwards_or_out_of_horizon_events(times):
    events = tuple(Opportunity(RFQ(t, "bid", 1, "standard", 100), 0.5) for t in times)

    with pytest.raises(ValueError, match="time"):
        EventTape(market(), seed=0, opportunities=events, terminal_price=100)


def test_unrepresentable_price_path_is_rejected_without_numpy_overflow():
    config = market(sizes=(SizeBucket(1, 0),), horizon=2, drift=1e308, volatility=0)

    with np.errstate(all="raise"), pytest.raises(ValueError, match="price path"):
        generate_tape(config, seed=0)


def test_market_copies_caller_owned_collections():
    sizes = [SizeBucket(1, 20)]
    flows = [Flow("standard", 1)]
    config = MarketConfig(sizes=sizes, flows=flows, volatility=0)
    first = generate_tape(config, seed=7)

    sizes.append(SizeBucket(5, 10))
    flows[0] = Flow("standard", 1, 0.5)

    assert config.total_rate == 40
    assert config.flows[0].cost_per_unit == 0
    assert generate_tape(config, seed=7) == first


def test_tape_copies_caller_owned_opportunity_lists():
    event = Opportunity(RFQ(0.5, "bid", 1, "standard", 100), 0.5)
    opportunities = [event]
    saved = EventTape(market(), seed=0, opportunities=opportunities, terminal_price=100)

    opportunities.clear()

    assert saved.opportunities == (event,)
