"""Compare single-bond raw service targeting under a common risk/service objective."""

import argparse
import io
import json
import platform
import time
from dataclasses import asdict, replace
from pathlib import Path

import matplotlib
import numpy as np
import scipy
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure

from mtp.events import generate_tape
from mtp.forward import evaluate_policy
from mtp.hit_ratio import HitRatioTarget, opportunity_volume, quote_marks, solve_hit_ratio
from mtp.inventory_control import ControlConfig, solve_inventory
from mtp.policies import HitRatioPolicy, InventoryPolicy
from mtp.reporting import comparison_figure, csv_text, json_text, source_hash
from mtp.scenario import load_scenario
from mtp.service_control import inventory_menu, solve_service_control, solve_service_quadratic
from mtp.simulation import run_simulation
from mtp.statistics import mean_interval

_METRICS = (
    "pnl",
    "objective",
    "inventory_exposure",
    "inventory_risk_cost",
    "service_penalty",
    "time_average_instantaneous_service",
    "size_weighted_hit_ratio",
    "fills",
    "filled_volume",
    "requested_volume",
    "final_inventory",
)
_LABELS = ("risk_only", "target_numerical", "target_quadratic")


def _interval(values):
    defined = [v for v in values if v is not None]
    if len(defined) >= 2:
        return mean_interval(defined)
    return dict(
        samples=len(defined),
        mean=defined[0] if defined else None,
        standard_error=None,
        lower=None,
        upper=None,
        confidence=0.95,
    )


def _controls(solution, target, time, inventory):
    if hasattr(solution, "controls_at"):
        return solution.controls_at(time, inventory)
    slopes, active = inventory_menu(solution, time, inventory)
    return solve_hit_ratio(
        solution.market, slopes, HitRatioTarget(target.level, 0), admissible=active
    )


def _run_case(market, dealer, config, baseline, target, seed, paths):
    durations = {}
    start = time.perf_counter()
    numerical = solve_service_control(market, config, target)
    durations["numerical_solve_seconds"] = time.perf_counter() - start
    start = time.perf_counter()
    quadratic = solve_service_quadratic(market, config, target)
    durations["quadratic_solve_seconds"] = time.perf_counter() - start
    inventories = numerical.inventories
    initial = numerical.controls_at(0, inventories)
    refinement = []
    coarse, coarse_controls = numerical, initial
    for factor in (2, 4):
        fine = solve_service_control(
            market, replace(config, time_steps=factor * config.time_steps), target
        )
        refined = fine.controls_at(0, inventories)
        refinement.append(
            dict(
                coarse_steps=coarse.config.time_steps,
                fine_steps=fine.config.time_steps,
                max_value_change=float(np.max(abs(coarse.values - fine.values[::2]))),
                max_initial_quote_change=float(
                    np.nanmax(abs(coarse_controls.offsets - refined.offsets))
                ),
                max_initial_service_change=float(
                    np.max(abs(coarse_controls.service - refined.service))
                ),
            )
        )
        coarse, coarse_controls = fine, refined
    solutions = dict(zip(_LABELS, (baseline, numerical, quadratic)))
    policies = dict(
        risk_only=InventoryPolicy(baseline),
        target_numerical=HitRatioPolicy(numerical),
        target_quadratic=HitRatioPolicy(quadratic),
    )
    laws = {}
    start = time.perf_counter()
    for label, policy in policies.items():
        laws[label] = evaluate_policy(
            market,
            policy,
            dealer,
            risk_aversion=config.risk_aversion,
            inventory_step=config.inventory_step,
            time_steps=60,
            service_target=target,
        )
    durations["all_forward_evaluations_seconds"] = time.perf_counter() - start
    samples = []
    replay = None
    start = time.perf_counter()
    for offset in range(paths):
        tape = generate_tape(market, seed + offset)
        results = {
            label: run_simulation(tape, policy, dealer, service_target=target)
            for label, policy in policies.items()
        }
        if replay is None:
            replay = results
        for label, result in results.items():
            metrics = result.summary(config.risk_aversion)
            samples.append(
                dict(seed=seed + offset, policy=label, **{key: metrics[key] for key in _METRICS})
            )
    durations["all_replays_seconds"] = time.perf_counter() - start
    reports = {
        label: dict(
            forward=laws[label].summary(),
            monte_carlo={
                key: _interval([r[key] for r in samples if r["policy"] == label])
                for key in _METRICS
            },
            undefined_realized_ratios=sum(
                r["size_weighted_hit_ratio"] is None for r in samples if r["policy"] == label
            ),
        )
        for label in policies
    }
    paired = {}
    for key in ("objective", "pnl", "service_penalty", "time_average_instantaneous_service"):
        left = np.array([r[key] for r in samples if r["policy"] == "target_numerical"])
        right = np.array([r[key] for r in samples if r["policy"] == "risk_only"])
        paired[key] = mean_interval(left - right)
    times = numerical.times[:, None]
    q = inventories[None, :]
    exact = numerical.controls_at(times, q)
    approx = quadratic.controls_at(times, q)
    quote_error = approx.offsets - exact.offsets
    proxy = np.array([quadratic.value_at(t, inventories) for t in numerical.times])
    summary = dict(
        target=asdict(target),
        policies=reports,
        refinement=refinement,
        max_dual_residual=max(
            numerical.max_dual_residual,
            float(np.max(abs(exact.residual))),
            float(np.max(abs(approx.residual))),
        ),
        approximation=dict(
            max_quote_error=float(np.nanmax(abs(quote_error))),
            uniform_quote_rmse=float(np.sqrt(np.nanmean(quote_error**2))),
            max_value_error=float(np.max(abs(proxy - numerical.values))),
        ),
        initial_value=dict(
            numerical=numerical.value_at(0, dealer.initial_inventory),
            quadratic_proxy=float(quadratic.value_at(0, dealer.initial_inventory)),
        ),
        paired_numerical_minus_baseline=paired,
    )
    quotes = []
    for t in (0, 0.95 * market.horizon):
        for label, solution in solutions.items():
            controls = _controls(solution, target, t, inventories)
            for i, position in enumerate(inventories):
                for j, (side, bucket, flow) in enumerate(quote_marks(market)):
                    quote = float(controls.offsets[i, j])
                    quotes.append(
                        dict(
                            policy=label,
                            time=t,
                            inventory=float(position),
                            side=side,
                            size=bucket.size,
                            flow=flow.name,
                            offset=quote if np.isfinite(quote) else None,
                            dual=float(controls.dual[i]),
                            instantaneous_service=float(controls.service[i]),
                            service_capacity=float(controls.capacity[i]),
                            instantaneous_service_penalty=target.strength
                            * opportunity_volume(market)
                            / 2
                            * (float(controls.service[i]) - target.level) ** 2,
                        )
                    )
    selected = np.unique(np.linspace(0, config.time_steps, 25, dtype=int))
    arrays = dict(
        inventories=inventories,
        times=numerical.times,
        sampled_times=numerical.times[selected],
        numerical_values=numerical.values[selected],
        quadratic_values=proxy[selected],
        quadratic_coefficients=quadratic.coefficients,
        closure_dual=quadratic.closure_dual,
        initial_numerical_dual=initial.dual,
        initial_numerical_service=initial.service,
        initial_quadratic_dual=approx.dual[0],
        initial_quadratic_service=approx.service[0],
    )
    return summary, samples, quotes, arrays, solutions, replay, durations


def _comparison(solutions, target, units):
    figure = Figure(figsize=(11, 8))
    FigureCanvasAgg(figure)
    axes = figure.subplots(2, 2).ravel()
    q = solutions["target_numerical"].inventories
    smallest = min(solutions["target_numerical"].market.sizes, key=lambda b: b.size)
    for color, (label, solution) in enumerate(solutions.items()):
        controls = _controls(solution, target, 0, q)
        display = label.replace("_", " ")
        if label != "risk_only":
            axes[0].plot(
                q, [solution.value_at(0, float(x)) for x in q], color=f"C{color}", label=display
            )
        for j, (side, bucket, flow) in enumerate(quote_marks(solution.market)):
            if bucket != smallest or flow != solution.market.flows[0]:
                continue
            axes[1].plot(
                q,
                controls.offsets[:, j],
                "-" if side == "bid" else "--",
                color=f"C{color}",
                label=f"{display} {side}",
            )
        axes[2].plot(q, controls.dual, color=f"C{color}", label=display)
        axes[3].plot(q, controls.service, color=f"C{color}", label=display)
    quadratic = solutions["target_quadratic"]
    axes[2].axhline(
        quadratic.closure_dual[0], color="black", linestyle=":", label="quadratic closure"
    )
    controls = quadratic.controls_at(0, q)
    axes[3].plot(q, controls.capacity, color="gray", linestyle=":", label="admissible capacity")
    axes[3].axhline(target.level, color="black", linestyle="--", label="preferred target")
    for axis, title, ylabel in zip(
        axes,
        (
            "Target numerical value and proxy",
            "Smallest-size quotes",
            "Applied duals and quadratic closure",
            "Instantaneous expected service",
        ),
        (units["cash"], units["price"], units["price"], "requested-volume fraction"),
    ):
        axis.set(title=title, xlabel=f"Inventory ({units['quantity']})", ylabel=ylabel)
        axis.grid(alpha=0.25)
        axis.legend(fontsize=7)
    figure.suptitle(f"Raw hit-ratio control, target={target.level:g}, strength={target.strength:g}")
    figure.tight_layout()
    return figure


def _tradeoffs(cases, units):
    figure = Figure(figsize=(11, 8))
    FigureCanvasAgg(figure)
    for axis, key, title in zip(
        figure.subplots(2, 2).ravel(),
        ("time_average_instantaneous_service", "pnl", "objective", "inventory_exposure"),
        (
            "Expected time-averaged service",
            "Expected net PnL",
            "Expected common objective",
            "Expected inventory exposure",
        ),
    ):
        for color, level in enumerate(sorted({c["target"]["level"] for c in cases})):
            rows = sorted(
                [c for c in cases if c["target"]["level"] == level],
                key=lambda c: c["target"]["strength"],
            )
            for label, style in zip(_LABELS, (":", "-", "--")):
                axis.plot(
                    [c["target"]["strength"] for c in rows],
                    [c["policies"][label]["forward"][key] for c in rows],
                    style,
                    marker="o",
                    markersize=3,
                    color=f"C{color}",
                    label=f"target={level:g} {label.replace('_', ' ')}",
                )
        axis.set(title=title, xlabel=f"Penalty strength ({units['price']})")
        if key == "time_average_instantaneous_service":
            axis.set_ylabel("Requested-volume fraction")
        elif key == "inventory_exposure":
            axis.set_ylabel(f"{units['quantity']} squared × {units['time']}")
        else:
            axis.set_ylabel(units["cash"])
        axis.grid(alpha=0.25)
        axis.legend(fontsize=7)
    figure.suptitle("Identical market, inventory risk, and evaluation target for each comparison")
    figure.tight_layout()
    return figure


def _validation(case, units):
    figure = Figure(figsize=(11, 4))
    FigureCanvasAgg(figure)
    for axis, key in zip(figure.subplots(1, 2), ("pnl", "objective")):
        for i, label in enumerate(_LABELS):
            entry = case["policies"][label]
            sample = entry["monte_carlo"][key]
            axis.errorbar(
                sample["mean"],
                i - 0.1,
                xerr=[[sample["mean"] - sample["lower"]], [sample["upper"] - sample["mean"]]],
                fmt="o",
                color="C0",
                capsize=3,
                label="Monte Carlo 95% mean interval" if i == 0 else None,
            )
            axis.scatter(
                entry["forward"][key],
                i + 0.1,
                color="black",
                marker="D",
                label="Forward expectation" if i == 0 else None,
            )
        axis.set_yticks(range(3), [label.replace("_", " ") for label in _LABELS])
        axis.set_xlabel(f"{'Net PnL' if key == 'pnl' else 'Penalized objective'} ({units['cash']})")
        axis.grid(alpha=0.25)
        axis.legend(fontsize=8)
    figure.suptitle("Forward law versus paired replay samples in the displayed case")
    figure.tight_layout()
    return figure


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=Path("configs/hit-ratio-scenario.json"))
    parser.add_argument("--study", type=Path, default=Path("configs/hit-ratio-study.json"))
    parser.add_argument("--seed", type=int)
    parser.add_argument("--output-dir", type=Path, default=Path("results/hit-ratio-comparison"))
    args = parser.parse_args()
    try:
        scenario, market, dealer = load_scenario(args.config, args.seed)
        study = json.loads(args.study.read_text())
        if set(study) != {
            "risk_aversion",
            "inventory_step",
            "time_steps",
            "paths",
            "target_levels",
            "strengths",
        }:
            raise ValueError("unexpected or missing hit-ratio study fields")
        for key in ("paths", "time_steps"):
            if type(study[key]) is not int or study[key] < 2:
                raise ValueError(f"{key} must be an integer >= 2")
        for key in ("target_levels", "strengths"):
            if not study[key] or len(study[key]) != len(set(study[key])):
                raise ValueError(f"{key} must be nonempty and unique")
        targets = [
            HitRatioTarget(level, strength)
            for level in study["target_levels"]
            for strength in study["strengths"]
        ]
        if dealer.terminal_cost_per_unit:
            raise ValueError("comparison requires zero terminal cost")
        if min(b.size for b in market.sizes) > 2 * dealer.inventory_limit:
            raise ValueError("comparison needs an admissible request size")
        opportunity_volume(market)
        config = ControlConfig(
            dealer.inventory_limit,
            study["inventory_step"],
            study["risk_aversion"],
            study["time_steps"],
        )
        start = time.perf_counter()
        baseline = solve_inventory(market, config)
        baseline_seconds = time.perf_counter() - start
        cases = []
        samples = []
        quotes = []
        arrays = {}
        details = []
        timings = []
        for index, target in enumerate(targets):
            case, rows, quote_data, tables, solutions, replay, durations = _run_case(
                market, dealer, config, baseline, target, scenario["seed"], study["paths"]
            )
            cases.append(case)
            details.append((solutions, replay))
            timings.append(dict(target=asdict(target), **durations))
            samples.extend(
                dict(case=index, target=target.level, strength=target.strength, **r) for r in rows
            )
            quotes.extend(
                dict(case=index, target=target.level, strength=target.strength, **r)
                for r in quote_data
            )
            arrays.update({f"case_{index}_{key}": value for key, value in tables.items()})
            print(
                f"Compared target={target.level:g}, strength={target.strength:g}, "
                f"{study['paths']} shared tapes",
                flush=True,
            )
        demo = max(range(len(cases)), key=lambda i: targets[i].level * targets[i].strength)
        fingerprint = source_hash()
        summary = dict(
            scope="Independently specified single-bond BC2026 mechanism study",
            seed=scenario["seed"],
            seeds=list(range(scenario["seed"], scenario["seed"] + study["paths"])),
            source_sha256=fingerprint,
            units=scenario["units"],
            market=asdict(market),
            dealer=asdict(dealer),
            control=asdict(config),
            opportunity_volume_per_time=opportunity_volume(market),
            displayed_case=demo,
            environment=dict(
                python=platform.python_version(),
                numpy=np.__version__,
                scipy=scipy.__version__,
                matplotlib=matplotlib.__version__,
            ),
            solvers=dict(
                reference="explicit Euler; dt * total_rate <= 1",
                dual="safeguarded Newton, dimensionless residual <= 1e-11",
                coefficients="DOP853, rtol=1e-10, atol=1e-12",
                forward="DOP853, rtol=1e-8, atol=1e-10, 60 output/max-step intervals",
                replay_service="5-point Gauss-Legendre, split at RFQs and policy time knots",
            ),
            cases=cases,
        )
        measured = dict(
            source_sha256=fingerprint,
            platform=platform.platform(),
            unit="seconds",
            protocol="Single observed computation per entry; no performance guarantee",
            risk_only_solve_seconds=baseline_seconds,
            cases=timings,
        )
        exports = {
            "config.json": json_text(scenario).encode(),
            "study.json": json_text(study).encode(),
            "summary.json": json_text(summary).encode(),
            "timings.json": json_text(measured).encode(),
            "samples.csv": csv_text(samples).encode(),
            "quotes.csv": csv_text(quotes).encode(),
        }
        archive = io.BytesIO()
        np.savez_compressed(archive, **arrays)
        exports["controls.npz"] = archive.getvalue()
        for filename, figure in (
            ("comparison.png", _comparison(details[demo][0], targets[demo], scenario["units"])),
            ("tradeoffs.png", _tradeoffs(cases, scenario["units"])),
            ("validation.png", _validation(cases[demo], scenario["units"])),
            ("simulation.png", comparison_figure(details[demo][1], scenario)),
        ):
            image = io.BytesIO()
            figure.savefig(image, format="png", dpi=150)
            exports[filename] = image.getvalue()
    except (ValueError, TypeError, KeyError, OSError, OverflowError) as error:
        parser.error(str(error))
    args.output_dir.mkdir(parents=True, exist_ok=True)
    for filename, content in exports.items():
        (args.output_dir / filename).write_bytes(content)
    print(f"Hit-ratio comparison written to {args.output_dir}")


if __name__ == "__main__":
    main()
