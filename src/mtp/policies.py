"""Quote policies operating on current request and dealer information."""

import math
from collections.abc import Callable
from dataclasses import dataclass

from mtp.accounting import DealerState
from mtp.events import RFQ
from mtp.inventory_control import ControlSolution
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


@dataclass(frozen=True)
class InventoryPolicy:
    solution: ControlSolution

    def __call__(self, context: QuoteContext) -> float:
        if context.horizon != self.solution.market.horizon:
            raise ValueError("policy horizon differs from the control solution")
        request = context.request
        model = next(
            (
                bucket.fill_model
                for bucket in self.solution.market.sizes
                if bucket.size == request.size
            ),
            None,
        )
        if model != context.fill_model:
            raise ValueError("policy fill model differs from the control solution")
        return self.solution.quote(
            request.time, context.state.inventory, request.side, request.size, request.flow
        )
