"""Quote policies operating on current request and dealer information."""

import math
from collections.abc import Callable
from dataclasses import dataclass

from mtp.accounting import DealerState
from mtp.events import RFQ
from mtp.inventory_control import ControlSolution
from mtp.quadratic_control import QuadraticSolution
from mtp.quotes import LogisticQuoteModel
from mtp.service_control import HitRatioQuadraticSolution, HitRatioSolution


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


def _control_quote(solution: ControlSolution | QuadraticSolution, context: QuoteContext) -> float:
    if context.horizon != solution.market.horizon:
        raise ValueError("policy horizon differs from the control solution")
    request = context.request
    model = next(
        (bucket.fill_model for bucket in solution.market.sizes if bucket.size == request.size),
        None,
    )
    if model != context.fill_model:
        raise ValueError("policy fill model differs from the control solution")
    return solution.quote(
        request.time, context.state.inventory, request.side, request.size, request.flow
    )


@dataclass(frozen=True)
class InventoryPolicy:
    solution: ControlSolution

    def __post_init__(self):
        if isinstance(self.solution, HitRatioSolution):
            raise ValueError("hit-ratio solutions require HitRatioPolicy")

    def __call__(self, context: QuoteContext) -> float:
        return _control_quote(self.solution, context)


@dataclass(frozen=True)
class QuadraticPolicy:
    solution: QuadraticSolution

    def __post_init__(self):
        if isinstance(self.solution, HitRatioQuadraticSolution):
            raise ValueError("hit-ratio solutions require HitRatioPolicy")

    def __call__(self, context: QuoteContext) -> float:
        return _control_quote(self.solution, context)


@dataclass(frozen=True)
class HitRatioPolicy:
    solution: HitRatioSolution | HitRatioQuadraticSolution

    def __call__(self, context: QuoteContext) -> float:
        return _control_quote(self.solution, context)
