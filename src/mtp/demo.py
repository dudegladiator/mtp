"""Small deterministic RFQ demonstrations using the shared research models."""

from dataclasses import asdict
from pathlib import Path

from mtp.events import generate_tape
from mtp.hit_ratio import HitRatioTarget, QualityTarget
from mtp.inventory_control import ControlConfig, solve_inventory
from mtp.policies import HitRatioPolicy, InventoryPolicy
from mtp.reporting import ledger_rows, quote_rows, source_hash, tape_rows
from mtp.scenario import load_scenario
from mtp.service_control import solve_service_control
from mtp.simulation import run_simulation


def run_demo(
    config_path: str | Path,
    *,
    seed: int = 2026,
    risk_aversion: float = 0.03,
    target: float = 0.2,
    strength: float = 8,
    sensitivity: float = 3,
) -> dict:
    """Replay one illustrative path, without a service-matching or batch search.

    Both target policies use the same preferred level. Their attained service
    need not match. Common scoring has zero evaluation service-penalty strength.
    """
    if type(seed) is not int or seed < 0:
        raise ValueError("demo seed must be a nonnegative integer")
    scenario, market, dealer = load_scenario(Path(config_path), seed)
    if (
        dealer.inventory_limit > 20
        or len(market.sizes) > 3
        or len(market.flows) > 2
        or market.total_rate * market.horizon > 180
    ):
        raise ValueError(
            "demo supports at most 41 inventory states, 3 sizes, 2 flows and 180 expected RFQs"
        )
    config = ControlConfig(
        dealer.inventory_limit,
        risk_aversion=risk_aversion,
        time_steps=180,
        terminal_cost_per_unit=dealer.terminal_cost_per_unit,
    )
    raw_target = HitRatioTarget(target, strength)
    quality_target = QualityTarget.from_costs(market, target, strength, sensitivity=sensitivity)
    scoring = QualityTarget.from_costs(market, target, 0, sensitivity=sensitivity)
    policies = dict(
        risk_only=InventoryPolicy(solve_inventory(market, config)),
        raw_target=HitRatioPolicy(solve_service_control(market, config, raw_target)),
        quality_target=HitRatioPolicy(solve_service_control(market, config, quality_target)),
    )
    tape = generate_tape(market, seed)
    requests = tape_rows(tape)
    results = {
        name: run_simulation(tape, policy, dealer, evaluation_target=scoring)
        for name, policy in policies.items()
    }
    summaries = {name: result.summary(risk_aversion) for name, result in results.items()}
    for summary in summaries.values():
        summary["economic_objective"] = summary["pnl"] - summary["inventory_risk_cost"]
    return dict(
        config=scenario,
        parameters=dict(
            seed=seed,
            risk_aversion=risk_aversion,
            target=target,
            strength=strength,
            sensitivity=sensitivity,
            time_steps=config.time_steps,
            inventory_step=config.inventory_step,
        ),
        tape=requests,
        ledgers={name: ledger_rows(result, requests) for name, result in results.items()},
        summaries=summaries,
        quotes={name: quote_rows(policy.solution, [0]) for name, policy in policies.items()},
        targets=dict(
            risk_only=None,
            raw_target=asdict(raw_target),
            quality_target=asdict(quality_target),
        ),
        source_sha256=source_hash(),
    )
