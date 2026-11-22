"""Dealer-side inventory, cash, and marked-wealth accounting."""

import math
from dataclasses import dataclass
from fractions import Fraction
from typing import Literal


@dataclass(frozen=True)
class DealerState:
    inventory: float
    cash: float

    def __post_init__(self):
        if not math.isfinite(self.inventory) or not math.isfinite(self.cash):
            raise ValueError("inventory and cash must be finite")

    def wealth(self, reference_price: float) -> float:
        wealth = self.cash + self.inventory * reference_price
        if not math.isfinite(wealth):
            raise ValueError("marked wealth is outside the representable float range")
        return wealth


def inventory_change(side: Literal["bid", "ask"], size: float) -> float:
    if side not in ("bid", "ask"):
        raise ValueError("side must be bid or ask")
    if not math.isfinite(size) or size <= 0:
        raise ValueError("size must be finite and positive")
    return size if side == "bid" else -size


def project_inventory(inventory: float, change: float) -> float:
    """Add declared decimal quantities, retaining integer positions exactly."""
    position = Fraction(str(inventory)) + Fraction(str(change))
    return position.numerator if position.denominator == 1 else float(position)


def execute_trade(
    state: DealerState,
    *,
    side: Literal["bid", "ask"],
    size: float,
    reference_price: float,
    offset: float,
    cost_per_unit: float = 0,
) -> DealerState:
    """Apply one full fill, charging the configured cost once per asset unit."""
    quantity = inventory_change(side, size)
    if not all(math.isfinite(value) for value in (reference_price, offset, cost_per_unit)):
        raise ValueError("price, offset, and cost must be finite")
    if cost_per_unit < 0:
        raise ValueError("cost per unit must be nonnegative")
    price = reference_price - offset if side == "bid" else reference_price + offset
    return DealerState(
        inventory=project_inventory(state.inventory, quantity),
        cash=state.cash - quantity * price - size * cost_per_unit,
    )
