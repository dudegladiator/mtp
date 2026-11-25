"""Conditional BC2026 reconstruction with explicit horizon and volatility diagnostics."""

import argparse
import csv
import hashlib
import io
import json
import math
import time
from dataclasses import replace
from pathlib import Path

import numpy as np
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure

from mtp.accounting import project_inventory
from mtp.forward import evaluate_policy
from mtp.hit_ratio import HitRatioTarget
from mtp.inventory_control import ControlConfig
from mtp.policies import HitRatioPolicy, StationaryPolicy
from mtp.reporting import csv_text, json_text, source_hash
from mtp.scenario import load_scenario
from mtp.service_control import solve_service_control, solve_service_quadratic


def _source_data(path):
    manifest = json.loads((path / "extraction.json").read_text())
    for name, checksum in (
        (manifest["source_pdf"], manifest["sha256"]),
        (manifest["markers"], manifest["markers_sha256"]),
    ):
        if hashlib.sha256((path / name).read_bytes()).hexdigest() != checksum:
            raise ValueError("source or marker checksum mismatch")
    with (path / manifest["markers"]).open(newline="") as stream:
        rows = list(csv.DictReader(stream))
    return manifest, rows


def _quote_change(left, right):
    a = left.controls_at(0, left.inventories)
    b = right.controls_at(0, left.inventories)
    return dict(
        max_quote_change=float(np.nanmax(abs(a.offsets - b.offsets))),
        max_service_change=float(np.max(abs(a.service - b.service))),
    )


def _published_inputs(market, dealer, study):
    return (
        [(b.size, b.rate_per_side, b.fill_model.alpha, b.fill_model.beta) for b in market.sizes]
        == [(1, 500, 2, 2), (5, 200, 1.5, 1.5), (20, 50, 1, 1)]
        and market.horizon == 1
        and market.drift == 0
        and dealer.inventory_limit == 100
        and dealer.initial_inventory == 0
        and dealer.terminal_cost_per_unit == 0
        and [(f.probability, f.cost_per_unit) for f in market.flows] == [(1, 0)]
        and study["risk_aversion"] == 1
        and study["target"] == 0.1
        and study["diagnostic_strength"] == 10
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=Path("configs/bc-reconstruction.json"))
    parser.add_argument("--study", type=Path, default=Path("configs/bc-reconstruction-study.json"))
    parser.add_argument("--source-data", type=Path, default=Path("data/bc-2026"))
    parser.add_argument("--output-dir", type=Path, default=Path("results/bc-reconstruction"))
    args = parser.parse_args()
    try:
        manifest, observations = _source_data(args.source_data)
        scenario, market, dealer = load_scenario(args.config, None)
        quote_size = min(bucket.size for bucket in market.sizes)
        study = json.loads(args.study.read_text())
        if set(study) != {
            "risk_aversion",
            "inventory_step",
            "time_steps",
            "horizons",
            "target",
            "strengths",
            "diagnostic_strength",
            "volatilities",
            "quote_tolerance",
        }:
            raise ValueError("unexpected or missing reconstruction fields")
        horizons = study["horizons"]
        if (
            len(horizons) < 2
            or any(not math.isfinite(h) or h <= 0 for h in horizons)
            or horizons != sorted(set(horizons))
        ):
            raise ValueError("horizons must be positive, increasing, and unique")
        if (
            not study["strengths"]
            or len(set(study["strengths"])) != len(study["strengths"])
            or study["diagnostic_strength"] not in study["strengths"]
        ):
            raise ValueError("strengths must be unique and include diagnostic strength")
        if not study["volatilities"] or any(
            not math.isfinite(v) or v < 0 for v in study["volatilities"]
        ):
            raise ValueError("volatilities must be finite and nonnegative")
        if not math.isfinite(study["quote_tolerance"]) or study["quote_tolerance"] <= 0:
            raise ValueError("quote tolerance must be positive")
        if dealer.terminal_cost_per_unit:
            raise ValueError("reconstruction requires zero terminal cost")
        base_config = ControlConfig(
            dealer.inventory_limit,
            study["inventory_step"],
            study["risk_aversion"],
            study["time_steps"],
        )
        targets = [HitRatioTarget(study["target"], strength) for strength in study["strengths"]]
        cases = []
        quotes = []
        timings = []
        diagnostic = None
        for target in targets:
            start = time.perf_counter()
            previous = None
            checks = []
            for horizon in horizons:
                solving = replace(market, horizon=horizon)
                config = replace(
                    base_config,
                    time_steps=max(1, math.ceil(base_config.time_steps * horizon / market.horizon)),
                )
                numerical = solve_service_control(solving, config, target)
                if previous is not None:
                    checks.append(
                        dict(
                            coarse_horizon=previous.market.horizon,
                            fine_horizon=horizon,
                            **_quote_change(previous, numerical),
                        )
                    )
                previous = numerical
            quadratic = solve_service_quadratic(solving, config, target)
            forward = {
                name: evaluate_policy(
                    market,
                    StationaryPolicy(HitRatioPolicy(solution)),
                    dealer,
                    risk_aversion=config.risk_aversion,
                    inventory_step=config.inventory_step,
                    service_target=target,
                    time_steps=60,
                ).summary()
                for name, solution in [("numerical", numerical), ("quadratic", quadratic)]
            }
            case = dict(
                strength=target.strength,
                horizon_checks=checks,
                stationarity_converged=checks[-1]["max_quote_change"] <= study["quote_tolerance"],
                forward=forward,
                max_dual_residual=numerical.max_dual_residual,
            )
            cases.append(case)
            for name, solution in [("numerical", numerical), ("quadratic", quadratic)]:
                controls = solution.controls_at(0, numerical.inventories)
                for i, q in enumerate(numerical.inventories):
                    quotes.append(
                        dict(
                            strength=target.strength,
                            policy=name,
                            inventory=float(q),
                            ask=solution.quote(0, float(q), "ask", quote_size, market.flows[0].name)
                            if project_inventory(float(q), -quote_size) >= -config.inventory_limit
                            else None,
                            bid=solution.quote(0, float(q), "bid", quote_size, market.flows[0].name)
                            if project_inventory(float(q), quote_size) <= config.inventory_limit
                            else None,
                            service=float(controls.service[i]),
                            dual=float(controls.dual[i]),
                        )
                    )
            if target.strength == study["diagnostic_strength"]:
                diagnostic = (numerical, quadratic, config, target)
            timings.append(dict(strength=target.strength, seconds=time.perf_counter() - start))
            print(f"Reconstructed strength={target.strength:g}", flush=True)
        numerical, quadratic, config, target = diagnostic
        fine = solve_service_control(
            numerical.market, replace(config, time_steps=2 * config.time_steps), target
        )
        refinement = _quote_change(numerical, fine)
        refinement.update(
            coarse_steps=config.time_steps,
            fine_steps=fine.config.time_steps,
            max_aligned_value_change=float(np.max(abs(numerical.values - fine.values[::2]))),
        )
        sensitivity = []
        for volatility in study["volatilities"]:
            solution = (
                numerical
                if volatility == market.volatility
                else solve_service_control(
                    replace(numerical.market, volatility=volatility), config, target
                )
            )
            sensitivity.append(dict(volatility=volatility, **_quote_change(numerical, solution)))
        source_rows = []
        matching = _published_inputs(market, dealer, study)
        if matching:
            for obs in observations:
                if obs["metric"] in ("expected_service", "expected_objective"):
                    case = next((c for c in cases if c["strength"] == float(obs["strength"])), None)
                    if case is None:
                        continue
                    key = (
                        "time_average_instantaneous_service"
                        if obs["metric"] == "expected_service"
                        else "objective"
                    )
                    value = case["forward"]["numerical"][key]
                else:
                    q = float(obs["inventory"])
                    controls = numerical.controls_at(0, q)
                    value = (
                        numerical.quote(0, q, "ask", 1, market.flows[0].name)
                        if obs["metric"] == "ask_offset"
                        else float(
                            controls.service
                            if obs["metric"] == "instantaneous_service"
                            else controls.dual
                        )
                    )
                error = value - float(obs["value"])
                source_rows.append(
                    dict(
                        **obs,
                        calculated=value,
                        error=error,
                        within_graphical_uncertainty=abs(error) <= float(obs["uncertainty"]),
                    )
                )
        summary = dict(
            reproduction_status="conditional reconstruction",
            source_sha256=source_hash(),
            source=manifest,
            scenario=scenario,
            quote_size=quote_size,
            study=study,
            cases=cases,
            source_comparison_status="published inputs with declared missing-input assumptions"
            if matching
            else "configuration differs from published inputs",
            source_observations=source_rows,
            time_refinement=refinement,
            volatility_sensitivity=sensitivity,
            policy_interpretation=(
                "Quotes frozen at time zero of each declared solve horizon; "
                "reported convergence is measured, not assumed."
            ),
        )
        exports = {
            "config.json": json_text(scenario).encode(),
            "study.json": json_text(study).encode(),
            "summary.json": json_text(summary).encode(),
            "quotes.csv": csv_text(quotes).encode(),
            "source-comparison.csv": csv_text(source_rows).encode(),
            "timings.json": json_text(
                dict(cases=timings, protocol="Single observed durations")
            ).encode(),
        }
        figure = Figure(figsize=(13, 4))
        FigureCanvasAgg(figure)
        for axis, key, title in zip(
            figure.subplots(1, 3),
            ("ask", "service", "dual"),
            (f"Size-{quote_size:g} ask offset", "Instantaneous expected service", "Applied dual"),
        ):
            for name in ("numerical", "quadratic"):
                rows = [
                    r
                    for r in quotes
                    if r["strength"] == target.strength
                    and r["policy"] == name
                    and abs(r["inventory"]) <= min(50, dealer.inventory_limit)
                ]
                axis.plot([r["inventory"] for r in rows], [r[key] for r in rows], label=name)
            metric = {"ask": "ask_offset", "service": "instantaneous_service", "dual": "dual"}[key]
            markers = [r for r in source_rows if r["metric"] == metric]
            if markers:
                axis.errorbar(
                    [float(r["inventory"]) for r in markers],
                    [float(r["value"]) for r in markers],
                    yerr=[float(r["uncertainty"]) for r in markers],
                    fmt="k.",
                    label="Digitized source curve",
                )
            axis.set(
                title=title,
                xlabel="Inventory (" + scenario["units"]["quantity"] + ")",
                ylabel="Requested-volume fraction"
                if key == "service"
                else scenario["units"]["price"],
            )
            axis.grid(alpha=0.25)
            axis.legend(fontsize=8)
        figure.suptitle("Conditional reconstruction of BC2026 Figures 1 to 3")
        figure.tight_layout()
        image = io.BytesIO()
        figure.savefig(image, format="png", dpi=150)
        exports["reconstruction.png"] = image.getvalue()
        figure = Figure(figsize=(11, 4))
        FigureCanvasAgg(figure)
        left, right = figure.subplots(1, 2)
        for strength in study["strengths"]:
            rows = [
                r
                for r in quotes
                if r["strength"] == strength
                and r["policy"] == "numerical"
                and abs(r["inventory"]) <= min(50, dealer.inventory_limit)
            ]
            left.plot(
                [r["inventory"] for r in rows], [r["ask"] for r in rows], label=f"κ={strength:g}"
            )
        left.set(
            title="Quote sensitivity (Figure 4)",
            xlabel="Inventory (" + scenario["units"]["quantity"] + ")",
            ylabel="Ask offset (" + scenario["units"]["price"] + ")",
        )
        left.legend(fontsize=8)
        left.grid(alpha=0.25)
        right.plot(
            study["strengths"],
            [c["forward"]["numerical"]["time_average_instantaneous_service"] for c in cases],
            marker="o",
            label="Expected service",
        )
        right.axhline(study["target"], color="gray", linestyle="--", label="Target")
        right.set_xscale("symlog", linthresh=0.1)
        other = right.twinx()
        other.plot(
            study["strengths"],
            [c["forward"]["numerical"]["objective"] for c in cases],
            color="C1",
            marker="s",
            label="Penalized objective",
        )
        for axis, metric in ((right, "expected_service"), (other, "expected_objective")):
            markers = [r for r in source_rows if r["metric"] == metric]
            if markers:
                axis.errorbar(
                    [float(r["strength"]) for r in markers],
                    [float(r["value"]) for r in markers],
                    yerr=[float(r["uncertainty"]) for r in markers],
                    fmt="k.",
                    label="Source observations",
                )
        right.set(
            title="Frozen-policy outcomes (Figure 5)",
            xlabel="Penalty strength",
            ylabel="Expected service",
        )
        other.set_ylabel("Objective (" + scenario["units"]["cash"] + ")")
        right.legend(loc="upper left", fontsize=8)
        other.legend(loc="lower right", fontsize=8)
        figure.tight_layout()
        image = io.BytesIO()
        figure.savefig(image, format="png", dpi=150)
        exports["penalty.png"] = image.getvalue()
    except (ValueError, TypeError, KeyError, OSError, OverflowError) as error:
        parser.error(str(error))
    args.output_dir.mkdir(parents=True, exist_ok=True)
    for name, data in exports.items():
        (args.output_dir / name).write_bytes(data)


if __name__ == "__main__":
    main()
