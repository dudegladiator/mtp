"""Quote policies operating on current request and dealer information."""

import math
from collections.abc import Callable
from dataclasses import dataclass, replace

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


@dataclass(frozen=True)
class StationaryPolicy:
    """Freeze a supported policy at a declared solution time for separate execution."""

    policy: InventoryPolicy | QuadraticPolicy | HitRatioPolicy
    quote_time: float = 0

    def __post_init__(self):
        if type(self.policy) not in (InventoryPolicy, QuadraticPolicy, HitRatioPolicy):
            raise ValueError("stationary policy requires a supported control policy")
        if (
            not math.isfinite(self.quote_time)
            or not 0 <= self.quote_time <= self.policy.solution.market.horizon
        ):
            raise ValueError("quote time must be within the solution horizon")

    def __call__(self, context: QuoteContext) -> float:
        return self.policy(
            replace(
                context,
                request=replace(context.request, time=self.quote_time),
                horizon=self.policy.solution.market.horizon,
            )
        )


def base_policy(policy):
    return policy.policy if isinstance(policy, StationaryPolicy) else policy


def execution_market_matches(policy, market):
    """Allow estimated flow costs; a frozen policy may use a different solve horizon."""
    model = base_policy(policy).solution.market
    if isinstance(policy, StationaryPolicy):
        model = replace(model, horizon=market.horizon)
    return replace(model, flows=market.flows) == market and tuple(
        (f.name, f.probability) for f in model.flows
    ) == tuple((f.name, f.probability) for f in market.flows)
