"""Equally informed raw and quality-target policies on one actual RFQ market."""

from dataclasses import asdict, replace

import numpy as np

from mtp.events import generate_tape
from mtp.forward import evaluate_policy
from mtp.hit_ratio import HitRatioTarget, flow_service_weights, quote_marks, solve_hit_ratio
from mtp.inventory_control import solve_inventory
from mtp.policies import HitRatioPolicy, InventoryPolicy
from mtp.service_control import inventory_menu, solve_service_control
from mtp.simulation import run_simulation
from mtp.statistics import mean_interval

METRICS = (
    "pnl",
    "objective",
    "economic_objective",
    "flow_cost",
    "inventory_exposure",
    "inventory_risk_cost",
    "service_penalty",
    "filled_volume",
    "raw_time_average_instantaneous_service",
    "time_average_instantaneous_service",
)


def _ratio_summary(rows, key):
    values = [r[key] for r in rows if r[key] is not None]
    return dict(
        defined=len(values),
        undefined=len(rows) - len(values),
        mean=float(np.mean(values)) if values else None,
        interval=mean_interval(values) if len(values) >= 2 else None,
    )


def _initial_quotes(market, policies, target):
    marks = quote_marks(market)
    indices = {(s, b.size, f.name): j for j, (s, b, f) in enumerate(marks)}
    size = min(b.size for b in market.sizes)
    v = np.array([b.size * b.rate_per_side * f.probability for _, b, f in marks])
    scoring = flow_service_weights(market, target)
    w = np.array([scoring[f.name] for _, _, f in marks])
    rows = []
    for name, policy in policies.items():
        solution = policy.solution
        if isinstance(policy, HitRatioPolicy):
            control = solution.controls_at(0, solution.inventories)
            own_weights = flow_service_weights(market, solution.target)
        else:
            slopes, active = inventory_menu(solution, 0, solution.inventories)
            control = solve_hit_ratio(
                market, slopes, HitRatioTarget(target.level, 0), admissible=active
            )
            own_weights = flow_service_weights(market)
        probabilities = np.stack(
            [
                np.where(
                    np.isfinite(control.offsets[:, j]),
                    b.fill_model.fill_probability(np.nan_to_num(control.offsets[:, j])),
                    0,
                )
                for j, (_, b, _) in enumerate(marks)
            ],
            axis=-1,
        )
        raw_service = probabilities @ v / v.sum()
        quality_service = probabilities @ (v * w) / (v @ w)
        for i, q in enumerate(solution.inventories):
            for flow in market.flows:
                row = dict(
                    policy=name,
                    inventory=float(q),
                    size=size,
                    flow=flow.name,
                    actual_cost=flow.cost_per_unit,
                    scoring_weight=scoring[flow.name],
                    applied_dual=float(own_weights[flow.name] * control.dual[i]),
                    raw_service=float(raw_service[i]),
                    quality_service=float(quality_service[i]),
                )
                for side in ("bid", "ask"):
                    offset = control.offsets[i, indices[(side, size, flow.name)]]
                    row[side] = float(offset) if np.isfinite(offset) else None
                rows.append(row)
    return rows


def compare_quality(market, dealer, config, target, seed, paths):
    """Score all three policies under the explicit common quality target."""
    if type(paths) is not int or paths < 2:
        raise ValueError("comparison requires at least two independent paths")
    raw_target = HitRatioTarget(target.level, target.strength)
    quality_solution = solve_service_control(market, config, target)
    policies = dict(
        risk_only=InventoryPolicy(solve_inventory(market, config)),
        raw=HitRatioPolicy(solve_service_control(market, config, raw_target)),
        quality=HitRatioPolicy(quality_solution),
    )
    forward = {}
    for name, policy in policies.items():
        summary = evaluate_policy(
            market,
            policy,
            dealer,
            risk_aversion=config.risk_aversion,
            inventory_step=config.inventory_step,
            time_steps=60,
            evaluation_target=target,
        ).summary()
        summary["economic_objective"] = summary["pnl"] - summary["inventory_risk_cost"]
        forward[name] = summary
    samples = []
    for path_seed in range(seed, seed + paths):
        tape = generate_tape(market, path_seed)
        for name, policy in policies.items():
            summary = run_simulation(tape, policy, dealer, evaluation_target=target).summary(
                config.risk_aversion
            )
            summary["economic_objective"] = summary["pnl"] - summary["inventory_risk_cost"]
            row = dict(
                seed=path_seed,
                policy=name,
                **{key: summary[key] for key in METRICS},
                raw_hit_ratio=summary["size_weighted_hit_ratio"],
                quality_hit_ratio=summary["quality_adjusted_hit_ratio"],
            )
            for flow, metrics in summary["by_flow"].items():
                for key in ("filled_volume", "requested_volume", "flow_cost", "spread_revenue"):
                    row[f"flow_{flow}_{key}"] = metrics[key]
            samples.append(row)
    report = dict(
        evaluation_target=asdict(target),
        control_config=asdict(config),
        policies={
            name: dict(
                construction_target=asdict(policy.solution.target)
                if isinstance(policy, HitRatioPolicy)
                else None,
                cost_estimates={f.name: f.cost_per_unit for f in policy.solution.market.flows},
                forward=forward[name],
                monte_carlo={
                    key: mean_interval([r[key] for r in samples if r["policy"] == name])
                    for key in METRICS
                },
                realized_hit_ratios={
                    kind: _ratio_summary(
                        [r for r in samples if r["policy"] == name], kind + "_hit_ratio"
                    )
                    for kind in ("raw", "quality")
                },
            )
            for name, policy in policies.items()
        },
        max_dual_residual=quality_solution.max_dual_residual,
        construction_forward_gap=quality_solution.value_at(0, dealer.initial_inventory)
        - forward["quality"]["objective"],
        time_refinement=[],
    )
    for baseline in ("raw", "risk_only"):
        left = [r for r in samples if r["policy"] == "quality"]
        right = [r for r in samples if r["policy"] == baseline]
        report["paired_quality_minus_" + baseline] = {
            key: mean_interval([a[key] - b[key] for a, b in zip(left, right)]) for key in METRICS
        }
    previous = quality_solution
    for factor in (2, 4):
        fine = solve_service_control(
            market, replace(config, time_steps=factor * config.time_steps), target
        )
        a, b = previous.controls_at(0, previous.inventories), fine.controls_at(0, fine.inventories)
        mask = np.isfinite(a.offsets)
        report["time_refinement"].append(
            dict(
                coarse_steps=previous.config.time_steps,
                fine_steps=fine.config.time_steps,
                max_quote_change=float(np.max(abs(a.offsets[mask] - b.offsets[mask]), initial=0)),
                max_service_change=float(np.max(abs(a.service - b.service))),
                max_aligned_value_change=float(np.max(abs(previous.values - fine.values[::2]))),
            )
        )
        previous = fine
    return report, samples, _initial_quotes(market, policies, target)
