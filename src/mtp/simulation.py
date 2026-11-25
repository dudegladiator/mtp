"""Replay immutable opportunities through quote policies and reconcile their ledgers."""

import math
from dataclasses import dataclass, replace

from mtp.accounting import DealerState, execute_trade, inventory_change, project_inventory
from mtp.events import EventTape, Opportunity
from mtp.hit_ratio import HitRatioTarget, QualityTarget, flow_service_weights
from mtp.policies import Policy, QuoteContext
from mtp.service_evaluation import integrate_service, service_target_for, validate_service_policy


@dataclass(frozen=True)
class DealerConfig:
    inventory_limit: float
    initial_inventory: float = 0
    initial_cash: float = 0
    terminal_cost_per_unit: float = 0

    def __post_init__(self):
        if not all(
            math.isfinite(value)
            for value in (
                self.inventory_limit,
                self.initial_inventory,
                self.initial_cash,
                self.terminal_cost_per_unit,
            )
        ):
            raise ValueError("dealer parameters must be finite")
        if self.inventory_limit < 0 or abs(self.initial_inventory) > self.inventory_limit:
            raise ValueError("initial inventory must be within a nonnegative inventory limit")
        if self.terminal_cost_per_unit < 0:
            raise ValueError("terminal cost must be nonnegative")


@dataclass(frozen=True)
class LedgerEntry:
    time: float
    reference_price: float
    state: DealerState
    pnl: float
    outcome: str
    opportunity: Opportunity | None = None
    offset: float | None = None
    fill_probability: float | None = None
    spread_revenue: float = 0
    flow_cost: float = 0
    price_pnl: float = 0
    terminal_cost: float = 0
    inventory_exposure: float = 0


def _service(entries: tuple[LedgerEntry, ...] | list[LedgerEntry]) -> dict:
    requested = sum(entry.opportunity.request.size for entry in entries)
    filled = sum(entry.opportunity.request.size for entry in entries if entry.outcome == "filled")
    fills = sum(entry.outcome == "filled" for entry in entries)
    return {
        "opportunities": len(entries),
        "fills": fills,
        "inventory_blocked": sum(entry.outcome == "inventory_blocked" for entry in entries),
        "requested_volume": requested,
        "filled_volume": filled,
        "event_hit_ratio": fills / len(entries) if entries else None,
        "size_weighted_hit_ratio": filled / requested if requested else None,
    }


@dataclass(frozen=True)
class SimulationResult:
    tape: EventTape
    dealer: DealerConfig
    ledger: tuple[LedgerEntry, ...]
    service_target: HitRatioTarget | None = None
    service_penalty: float = 0
    service_integral: float = 0
    raw_service_integral: float = 0

    def summary(self, risk_aversion: float = 0) -> dict:
        if not math.isfinite(risk_aversion) or risk_aversion < 0:
            raise ValueError("risk aversion must be finite and nonnegative")
        final = self.ledger[-1]
        risk_cost = 0.5 * risk_aversion * self.tape.market.volatility**2 * final.inventory_exposure
        if not math.isfinite(risk_cost):
            raise ValueError("inventory risk cost is outside the representable float range")
        events = self.ledger[1:-1]
        attributed = final.spread_revenue - final.flow_cost + final.price_pnl - final.terminal_cost
        summary = {
            **_service(events),
            "pnl": final.pnl,
            "spread_revenue": final.spread_revenue,
            "flow_cost": final.flow_cost,
            "price_pnl": final.price_pnl,
            "terminal_cost": final.terminal_cost,
            "pnl_reconciliation_error": final.pnl - attributed,
            "inventory_exposure": final.inventory_exposure,
            "inventory_risk_cost": risk_cost,
            "objective": final.pnl - risk_cost,
            "final_inventory": final.state.inventory,
            "final_cash": final.state.cash,
            "terminal_marked_wealth": final.state.wealth(final.reference_price),
            "by_flow": {
                flow.name: _service(
                    [entry for entry in events if entry.opportunity.request.flow == flow.name]
                )
                for flow in self.tape.market.flows
            },
        }
        if self.service_target is not None:
            summary.update(
                service_target=self.service_target.level,
                service_strength=self.service_target.strength,
                service_penalty=self.service_penalty,
                time_average_instantaneous_service=self.service_integral / self.tape.market.horizon,
            )
            summary["objective"] -= self.service_penalty
            for flow in self.tape.market.flows:
                fills = [
                    entry
                    for entry in events
                    if entry.outcome == "filled" and entry.opportunity.request.flow == flow.name
                ]
                summary["by_flow"][flow.name].update(
                    flow_cost=sum(
                        entry.opportunity.request.size * flow.cost_per_unit for entry in fills
                    ),
                    spread_revenue=sum(
                        entry.opportunity.request.size * entry.offset for entry in fills
                    ),
                )
            if isinstance(self.service_target, QualityTarget):
                weights = flow_service_weights(self.tape.market, self.service_target)
                weighted_requested = sum(
                    weights[name] * row["requested_volume"]
                    for name, row in summary["by_flow"].items()
                )
                weighted_filled = sum(
                    weights[name] * row["filled_volume"] for name, row in summary["by_flow"].items()
                )
                summary.update(
                    service_measure="quality_adjusted",
                    service_weights=weights,
                    weighted_requested_volume=weighted_requested,
                    weighted_filled_volume=weighted_filled,
                    quality_adjusted_hit_ratio=weighted_filled / weighted_requested
                    if weighted_requested
                    else None,
                    raw_time_average_instantaneous_service=(
                        self.raw_service_integral / self.tape.market.horizon
                    ),
                )
        return summary


def run_simulation(
    tape: EventTape,
    policy: Policy,
    dealer: DealerConfig,
    *,
    service_target: HitRatioTarget | None = None,
    evaluation_target: HitRatioTarget | None = None,
) -> SimulationResult:
    """Execute full fills within hard limits, with no policy access to future randomness."""
    market = tape.market
    service_target = service_target_for(policy, service_target, evaluation_target=evaluation_target)
    if service_target is not None:
        validate_service_policy(policy, market, dealer, service_target)
    state = DealerState(dealer.initial_inventory, dealer.initial_cash)
    initial_wealth = state.wealth(market.initial_price)
    ledger = [LedgerEntry(0, market.initial_price, state, 0, "initial")]
    models = {bucket.size: bucket.fill_model for bucket in market.sizes}
    costs = {flow.name: flow.cost_per_unit for flow in market.flows}
    previous_time, previous_price = 0.0, market.initial_price
    spread_revenue = flow_cost = price_pnl = exposure = 0.0

    for event in tape.opportunities:
        request = event.request
        exposure += state.inventory**2 * (request.time - previous_time)
        price_pnl += state.inventory * (request.reference_price - previous_price)
        next_inventory = project_inventory(
            state.inventory, inventory_change(request.side, request.size)
        )
        offset, probability = None, 0.0
        if abs(next_inventory) > dealer.inventory_limit:
            outcome = "inventory_blocked"
        else:
            model = models[request.size]
            offset = float(policy(QuoteContext(request, state, market.horizon, model)))
            if not math.isfinite(offset):
                raise ValueError("policy offset must be finite")
            price = (
                request.reference_price - offset
                if request.side == "bid"
                else request.reference_price + offset
            )
            if not math.isfinite(price):
                raise ValueError("quote price is outside the representable float range")
            probability = float(model.fill_probability(offset))
            outcome = "not_filled"
            if event.fill_draw < probability:
                outcome = "filled"
                state = execute_trade(
                    state,
                    side=request.side,
                    size=request.size,
                    reference_price=request.reference_price,
                    offset=offset,
                    cost_per_unit=costs[request.flow],
                )
                spread_revenue += request.size * offset
                flow_cost += request.size * costs[request.flow]
        ledger.append(
            LedgerEntry(
                time=request.time,
                reference_price=request.reference_price,
                state=state,
                pnl=state.wealth(request.reference_price) - initial_wealth,
                outcome=outcome,
                opportunity=event,
                offset=offset,
                fill_probability=probability,
                spread_revenue=spread_revenue,
                flow_cost=flow_cost,
                price_pnl=price_pnl,
                inventory_exposure=exposure,
            )
        )
        previous_time, previous_price = request.time, request.reference_price

    exposure += state.inventory**2 * (market.horizon - previous_time)
    price_pnl += state.inventory * (tape.terminal_price - previous_price)
    terminal_cost = abs(state.inventory) * dealer.terminal_cost_per_unit
    ledger.append(
        replace(
            ledger[-1],
            time=market.horizon,
            reference_price=tape.terminal_price,
            pnl=state.wealth(tape.terminal_price) - initial_wealth - terminal_cost,
            outcome="terminal",
            opportunity=None,
            offset=None,
            fill_probability=None,
            price_pnl=price_pnl,
            terminal_cost=terminal_cost,
            inventory_exposure=exposure,
        )
    )
    result = SimulationResult(tape, dealer, tuple(ledger))
    if service_target is not None:
        penalty, integral = integrate_service(policy, market, dealer, result.ledger, service_target)
        raw_integral = integral
        if isinstance(service_target, QualityTarget):
            _, raw_integral = integrate_service(
                policy, market, dealer, result.ledger, HitRatioTarget(service_target.level, 0)
            )
        result = replace(
            result,
            service_target=service_target,
            service_penalty=penalty,
            service_integral=integral,
            raw_service_integral=raw_integral,
        )
    return result
