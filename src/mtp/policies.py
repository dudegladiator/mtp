"""Quote policies operating on current request and dealer information."""

import math
from collections.abc import Callable
from dataclasses import dataclass

from mtp.accounting import DealerState
from mtp.events import RFQ
from mtp.quotes import LogisticQuoteModel


@dataclass(frozen=True)
class QuoteContext:
    request: RFQ
    state: DealerState
    horizon: float
    fill_model: LogisticQuoteModel


Policy = Callable[[QuoteContext], float]


@dataclass(frozen=True)
class FixedSpread:
    offset: float

    def __post_init__(self):
        if not math.isfinite(self.offset):
            raise ValueError("fixed offset must be finite")

    def __call__(self, context: QuoteContext) -> float:
        return self.offset


def static_quote(context: QuoteContext) -> float:
    """Use the zero-inventory-cost, zero-flow-cost single-request optimum."""
    return context.fill_model.optimal_offset()
