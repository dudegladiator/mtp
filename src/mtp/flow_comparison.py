"""Matched raw-target policies with identical execution costs and different information."""

from dataclasses import asdict, replace

from mtp.events import generate_tape
from mtp.forward import evaluate_policy
from mtp.inventory_control import solve_inventory
from mtp.policies import HitRatioPolicy, InventoryPolicy
from mtp.service_control import solve_service_control
from mtp.simulation import run_simulation
from mtp.statistics import mean_interval

METRICS = (
    "pnl",
    "objective",
    "flow_cost",
    "inventory_exposure",
    "inventory_risk_cost",
    "service_penalty",
    "filled_volume",
    "time_average_instantaneous_service",
)


def compare_flows(market, dealer, config, target, seed, paths):
    """Evaluate cost-aware risk-only and cost-unaware/informed raw-target policies."""
    if type(paths) is not int or paths < 2:
        raise ValueError("comparison requires at least two independent paths")
    unaware = replace(market, flows=tuple(replace(f, cost_per_unit=0) for f in market.flows))
    policies = dict(
        risk_only=InventoryPolicy(solve_inventory(market, config)),
        raw_unaware=HitRatioPolicy(solve_service_control(unaware, config, target)),
        raw_informed=HitRatioPolicy(solve_service_control(market, config, target)),
    )
    forward = {
        name: evaluate_policy(
            market,
            policy,
            dealer,
            risk_aversion=config.risk_aversion,
            inventory_step=config.inventory_step,
            time_steps=60,
            service_target=target,
        ).summary()
        for name, policy in policies.items()
    }
    samples = []
    for path_seed in range(seed, seed + paths):
        tape = generate_tape(market, path_seed)
        for name, policy in policies.items():
            summary = run_simulation(tape, policy, dealer, service_target=target).summary(
                config.risk_aversion
            )
            row = dict(seed=path_seed, policy=name, **{key: summary[key] for key in METRICS})
            for flow, metrics in summary["by_flow"].items():
                for metric in ("filled_volume", "requested_volume", "flow_cost", "spread_revenue"):
                    row[f"flow_{flow}_{metric}"] = metrics[metric]
            samples.append(row)
    report = dict(
        market=asdict(market),
        target=asdict(target),
        policy_cost_estimates={
            name: {f.name: f.cost_per_unit for f in policy.solution.market.flows}
            for name, policy in policies.items()
        },
        policies={
            name: dict(
                forward=forward[name],
                monte_carlo={
                    key: mean_interval([r[key] for r in samples if r["policy"] == name])
                    for key in METRICS
                },
            )
            for name in policies
        },
    )
    for baseline in ("raw_unaware", "risk_only"):
        paired = {}
        for key in METRICS:
            left = [r[key] for r in samples if r["policy"] == "raw_informed"]
            right = [r[key] for r in samples if r["policy"] == baseline]
            paired[key] = mean_interval([a - b for a, b in zip(left, right)])
        report[
            "paired_informed_minus_" + ("unaware" if baseline == "raw_unaware" else baseline)
        ] = paired
    return report, samples
