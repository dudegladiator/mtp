"""Policy-independent RFQ opportunities and arithmetic Brownian reference prices."""

import math
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal

import numpy as np

from mtp.quotes import LogisticQuoteModel


@dataclass(frozen=True)
class Flow:
    name: str
    probability: float
    cost_per_unit: float = 0

    def __post_init__(self):
        if not self.name:
            raise ValueError("flow name must be nonempty")
        if not math.isfinite(self.probability) or self.probability < 0:
            raise ValueError("flow probability must be finite and nonnegative")
        if not math.isfinite(self.cost_per_unit) or self.cost_per_unit < 0:
            raise ValueError("flow cost must be finite and nonnegative")


@dataclass(frozen=True)
class SizeBucket:
    size: float
    rate_per_side: float
    fill_model: LogisticQuoteModel = LogisticQuoteModel(2, 2)

    def __post_init__(self):
        if not math.isfinite(self.size) or self.size <= 0:
            raise ValueError("request size must be finite and positive")
        if not math.isfinite(self.rate_per_side) or self.rate_per_side < 0:
            raise ValueError("opportunity rate must be finite and nonnegative")


@dataclass(frozen=True)
class MarketConfig:
    sizes: Sequence[SizeBucket]
    flows: Sequence[Flow]
    horizon: float = 1
    initial_price: float = 100
    drift: float = 0
    volatility: float = 1

    def __post_init__(self):
        object.__setattr__(self, "sizes", tuple(self.sizes))
        object.__setattr__(self, "flows", tuple(self.flows))
        if not all(
            math.isfinite(value)
            for value in (self.horizon, self.initial_price, self.drift, self.volatility)
        ):
            raise ValueError("market parameters must be finite")
        if self.horizon <= 0 or self.volatility < 0:
            raise ValueError("horizon must be positive and volatility nonnegative")
        if not self.sizes or len({bucket.size for bucket in self.sizes}) != len(self.sizes):
            raise ValueError("request sizes must be nonempty and unique")
        if not self.flows or len({flow.name for flow in self.flows}) != len(self.flows):
            raise ValueError("flow names must be nonempty and unique")
        if not math.isclose(
            sum(flow.probability for flow in self.flows), 1, rel_tol=0, abs_tol=1e-12
        ):
            raise ValueError("flow probabilities must sum to one")
        if not math.isfinite(self.total_rate * self.horizon):
            raise ValueError("expected opportunity count must be finite")

    @property
    def total_rate(self) -> float:
        return 2 * sum(bucket.rate_per_side for bucket in self.sizes)


@dataclass(frozen=True)
class RFQ:
    time: float
    side: Literal["bid", "ask"]
    size: float
    flow: str
    reference_price: float

    def __post_init__(self):
        if not math.isfinite(self.time) or self.time < 0:
            raise ValueError("request time must be finite and nonnegative")
        if self.side not in ("bid", "ask") or not math.isfinite(self.size) or self.size <= 0:
            raise ValueError("request needs a dealer side and a positive finite size")
        if not math.isfinite(self.reference_price):
            raise ValueError("reference price must be finite")


@dataclass(frozen=True)
class Opportunity:
    request: RFQ
    fill_draw: float

    def __post_init__(self):
        if not math.isfinite(self.fill_draw) or not 0 <= self.fill_draw < 1:
            raise ValueError("execution draw must be in [0, 1)")


@dataclass(frozen=True)
class EventTape:
    market: MarketConfig
    seed: int
    opportunities: Sequence[Opportunity]
    terminal_price: float

    def __post_init__(self):
        object.__setattr__(self, "opportunities", tuple(self.opportunities))
        previous_time = 0.0
        sizes = {bucket.size for bucket in self.market.sizes}
        flows = {flow.name for flow in self.market.flows}
        for event in self.opportunities:
            request = event.request
            if not previous_time <= request.time <= self.market.horizon:
                raise ValueError("request times must be ordered and within the horizon")
            if request.size not in sizes:
                raise ValueError("request size is absent from the market configuration")
            if request.flow not in flows:
                raise ValueError("request flow is absent from the market configuration")
            previous_time = request.time
        if not math.isfinite(self.terminal_price):
            raise ValueError("terminal price must be finite")


def generate_tape(market: MarketConfig, seed: int) -> EventTape:
    """Sample Poisson counts and ordered uniform times, then independent prices and fills."""
    streams = np.random.SeedSequence(seed).spawn(3)
    arrivals, prices, fills = [np.random.default_rng(stream) for stream in streams]
    count = int(arrivals.poisson(market.total_rate * market.horizon))
    times = np.sort(arrivals.uniform(0, market.horizon, count))
    if count:
        rates = np.array([bucket.rate_per_side for bucket in market.sizes])
        size_indices = arrivals.choice(len(market.sizes), count, p=rates / rates.sum())
        flow_indices = arrivals.choice(
            len(market.flows), count, p=[flow.probability for flow in market.flows]
        )
        sides = arrivals.integers(0, 2, count)
    elapsed = np.diff(np.concatenate(([0], times, [market.horizon])))
    with np.errstate(over="ignore", invalid="ignore"):
        increments = market.drift * elapsed + market.volatility * np.sqrt(elapsed) * prices.normal(
            size=count + 1
        )
        reference_prices = market.initial_price + np.cumsum(increments)
    if not np.all(np.isfinite(reference_prices)):
        raise ValueError("price path is outside the representable float range")
    draws = fills.random(count)
    events = tuple(
        Opportunity(
            RFQ(
                time=float(times[i]),
                side="bid" if sides[i] == 0 else "ask",
                size=market.sizes[size_indices[i]].size,
                flow=market.flows[flow_indices[i]].name,
                reference_price=float(reference_prices[i]),
            ),
            fill_draw=float(draws[i]),
        )
        for i in range(count)
    )
    return EventTape(market, seed, events, terminal_price=float(reference_prices[-1]))
