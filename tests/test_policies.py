from dataclasses import replace

import pytest

from mtp.accounting import DealerState
from mtp.events import RFQ
from mtp.policies import FixedSpread, QuoteContext, static_quote
from mtp.quotes import LogisticQuoteModel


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
