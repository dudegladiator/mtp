"""Compare equally informed raw and quality-adjusted service targeting."""

import argparse
import io
import json
import platform
import time
from pathlib import Path

import matplotlib
import numpy as np
import scipy
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure

from mtp.hit_ratio import HitRatioTarget, QualityTarget
from mtp.inventory_control import ControlConfig
from mtp.quality_comparison import compare_quality
from mtp.reporting import csv_text, json_text, source_hash
from mtp.scenario import load_scenario

POLICIES = ("risk_only", "raw", "quality")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=Path("configs/quality-scenario.json"))
    parser.add_argument("--study", type=Path, default=Path("configs/quality-study.json"))
    parser.add_argument("--output-dir", type=Path, default=Path("results/quality-comparison"))
    args = parser.parse_args()
    try:
        scenario, market, dealer = load_scenario(args.config, None)
        study = json.loads(args.study.read_text())
        if set(study) != {
            "risk_aversion",
            "inventory_step",
            "time_steps",
            "paths",
            "target",
            "strengths",
            "quality_sensitivities",
        }:
            raise ValueError("unexpected or missing quality study fields")
        if tuple(f.name for f in market.flows) != ("low", "high"):
            raise ValueError("scenario must declare low and high flows")
        if type(study["paths"]) is not int or study["paths"] < 2:
            raise ValueError("paths must be an integer >= 2")
        for field in ("strengths", "quality_sensitivities"):
            if not study[field] or len(set(study[field])) != len(study[field]):
                raise ValueError(field + " must be nonempty and unique")
        for strength in study["strengths"]:
            HitRatioTarget(study["target"], strength)
        for sensitivity in study["quality_sensitivities"]:
            QualityTarget.from_costs(market, study["target"], 0, sensitivity=sensitivity)
        config = ControlConfig(
            dealer.inventory_limit,
            study["inventory_step"],
            study["risk_aversion"],
            study["time_steps"],
            dealer.terminal_cost_per_unit,
        )
        cases, samples, quotes, timings = [], [], [], []
        for sensitivity in study["quality_sensitivities"]:
            for strength in study["strengths"]:
                start = time.perf_counter()
                target = QualityTarget.from_costs(
                    market, study["target"], strength, sensitivity=sensitivity
                )
                case, paths, curves = compare_quality(
                    market, dealer, config, target, scenario["seed"], study["paths"]
                )
                case["quality_sensitivity"] = sensitivity
                case["strength"] = strength
                samples.extend(dict(case=len(cases), **row) for row in paths)
                quotes.extend(dict(case=len(cases), **row) for row in curves)
                cases.append(case)
                timings.append(
                    dict(
                        quality_sensitivity=sensitivity,
                        strength=strength,
                        seconds=time.perf_counter() - start,
                    )
                )
                print(
                    f"Compared quality sensitivity={sensitivity:g}, strength={strength:g}",
                    flush=True,
                )
        summary = dict(
            scope=(
                "Declared synthetic one-bond, two-flow N2026 mechanism; fixed preferred targets, "
                "not a matched attained-service frontier or larger-table reproduction."
            ),
            source_reference="N2026 arXiv 2605.30643v1, equations (13) to (24)",
            source_sha256=source_hash(),
            cases=cases,
            seeds=list(range(scenario["seed"], scenario["seed"] + study["paths"])),
            environment=dict(
                python=platform.python_version(),
                numpy=np.__version__,
                scipy=scipy.__version__,
                matplotlib=matplotlib.__version__,
            ),
            evaluation=(
                "Every policy pays actual costs and is scored under the same quality target "
                "within a case. Both raw and quality expected service are reported."
            ),
        )
        exports = {
            "config.json": json_text(scenario).encode(),
            "study.json": json_text(study).encode(),
            "summary.json": json_text(summary).encode(),
            "samples.csv": csv_text(samples).encode(),
            "quotes.csv": csv_text(quotes).encode(),
            "timings.json": json_text(
                dict(cases=timings, protocol="Single observed durations")
            ).encode(),
        }

        def save(figure, name):
            figure.tight_layout()
            data = io.BytesIO()
            figure.savefig(data, format="png", dpi=150)
            exports[name] = data.getvalue()

        selected = [c for c in cases if c["strength"] == max(study["strengths"])]
        primary = max(selected, key=lambda c: c["quality_sensitivity"])
        primary_index = cases.index(primary)
        metrics = (
            "raw_time_average_instantaneous_service",
            "time_average_instantaneous_service",
            "pnl",
            "objective",
        )
        titles = (
            "Expected raw service",
            "Expected quality service",
            "Expected net PnL",
            "Common quality objective",
        )
        figure = Figure(figsize=(11, 8))
        FigureCanvasAgg(figure)
        for axis, key, title in zip(figure.subplots(2, 2).ravel(), metrics, titles):
            for name in POLICIES:
                axis.plot(
                    [c["quality_sensitivity"] for c in selected],
                    [c["policies"][name]["forward"][key] for c in selected],
                    marker="o",
                    label=name.replace("_", " "),
                )
            axis.set(
                title=title,
                xlabel="Quality sensitivity (inverse cost units)",
                ylabel="Requested-volume fraction"
                if "service" in key
                else scenario["units"]["cash"],
            )
            axis.grid(alpha=0.25)
            axis.legend(fontsize=8)
        figure.suptitle(f"Known costs, common scoring within each case; κ={primary['strength']:g}")
        save(figure, "comparison.png")
        figure = Figure(figsize=(10, 4))
        FigureCanvasAgg(figure)
        left, right = figure.subplots(1, 2)
        for axis, flow in zip((left, right), market.flows):
            values = [
                primary["policies"][name]["forward"]["by_flow"][flow.name]["size_weighted_service"]
                for name in POLICIES
            ]
            axis.bar(POLICIES, [np.nan if value is None else value for value in values])
            if all(value is None for value in values):
                axis.text(0.5, 0.5, "No expected requests", transform=axis.transAxes, ha="center")
            axis.set(title=flow.name + " flow", ylabel="Original flow requested-volume fraction")
            axis.grid(axis="y", alpha=0.25)
        figure.suptitle(
            f"Flow allocation, sensitivity={primary['quality_sensitivity']:g}, "
            f"κ={primary['strength']:g}"
        )
        save(figure, "flow-service.png")
        figure = Figure(figsize=(11, 4))
        FigureCanvasAgg(figure)
        for axis, flow in zip(figure.subplots(1, 2), market.flows):
            for name in POLICIES:
                rows = [
                    r
                    for r in quotes
                    if r["case"] == primary_index and r["policy"] == name and r["flow"] == flow.name
                ]
                axis.plot(
                    [r["inventory"] for r in rows],
                    [r["ask"] for r in rows],
                    label=name.replace("_", " "),
                )
            axis.set(
                title=flow.name + " flow ask offset",
                xlabel="Inventory (" + scenario["units"]["quantity"] + ")",
                ylabel=scenario["units"]["price"],
            )
            axis.grid(alpha=0.25)
            axis.legend(fontsize=8)
        figure.suptitle(
            f"Smallest size={min(b.size for b in market.sizes):g}; "
            f"sensitivity={primary['quality_sensitivity']:g}, κ={primary['strength']:g}"
        )
        save(figure, "quotes.png")
        figure = Figure(figsize=(11, 8))
        FigureCanvasAgg(figure)
        for axis, key, title in zip(figure.subplots(2, 2).ravel(), metrics, titles):
            for x, name in enumerate(POLICIES):
                policy = primary["policies"][name]
                interval = policy["monte_carlo"][key]
                axis.errorbar(
                    x,
                    interval["mean"],
                    yerr=[
                        [interval["mean"] - interval["lower"]],
                        [interval["upper"] - interval["mean"]],
                    ],
                    fmt="o",
                    color="C0",
                    label="Replay mean, 95% interval" if x == 0 else None,
                )
                axis.plot(
                    x, policy["forward"][key], "kD", label="Forward expectation" if x == 0 else None
                )
            axis.set(
                title=title,
                xticks=range(3),
                xticklabels=POLICIES,
                ylabel="Requested-volume fraction"
                if "service" in key
                else scenario["units"]["cash"],
            )
            axis.grid(alpha=0.25)
            axis.legend(fontsize=8)
        figure.suptitle(
            f"{study['paths']} paired paths; "
            f"sensitivity={primary['quality_sensitivity']:g}, κ={primary['strength']:g}"
        )
        save(figure, "validation.png")
    except (ValueError, TypeError, KeyError, OSError, OverflowError) as error:
        parser.error(str(error))
    args.output_dir.mkdir(parents=True, exist_ok=True)
    for name, data in exports.items():
        (args.output_dir / name).write_bytes(data)


if __name__ == "__main__":
    main()
