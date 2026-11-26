"""Compare raw and quality target families at matched attained quality service."""

import argparse
import io
import json
import platform
import time
from dataclasses import replace
from pathlib import Path

import matplotlib
import numpy as np
import scipy
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure

from mtp.hit_ratio import HitRatioTarget, QualityTarget
from mtp.inventory_control import ControlConfig
from mtp.reporting import csv_text, json_text, source_hash
from mtp.scenario import load_scenario
from mtp.service_frontier import SERVICE, compare_frontier, path_budget


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=Path("configs/frontier-scenario.json"))
    parser.add_argument("--study", type=Path, default=Path("configs/frontier-study.json"))
    parser.add_argument("--output-dir", type=Path, default=Path("results/service-frontiers"))
    args = parser.parse_args()
    try:
        scenario, market, dealer = load_scenario(args.config, None)
        study = json.loads(args.study.read_text())
        fields = {
            "risk_aversion",
            "inventory_step",
            "time_steps",
            "forward_steps",
            "quality_sensitivity",
            "strengths",
            "levels",
            "services",
            "robustness_service",
            "pilot_paths",
            "minimum_paths",
            "maximum_paths",
            "half_width",
            "tolerance",
            "cases",
        }
        if set(study) != fields:
            raise ValueError("unexpected or missing frontier study fields")
        if tuple(f.name for f in market.flows) != ("low", "high"):
            raise ValueError("scenario must declare low and high flows")
        for key in ("strengths", "levels", "services"):
            if not study[key] or len(set(study[key])) != len(study[key]):
                raise ValueError(key + " must be nonempty and unique")
        for strength in study["strengths"]:
            HitRatioTarget(0.5, strength)
            if strength == 0:
                raise ValueError("frontier strengths must be positive; risk-only is separate")
        for service in [*study["services"], study["robustness_service"]]:
            HitRatioTarget(service, 0)
        path_budget(
            [dict(pnl=0, economic_objective=0)] * 2,
            study["half_width"],
            study["minimum_paths"],
            study["maximum_paths"],
        )
        if not study["cases"] or study["cases"][0]["name"] != "baseline":
            raise ValueError("the first case must be named baseline")
        names = [case["name"] for case in study["cases"]]
        if len(set(names)) != len(names) or not all(isinstance(n, str) and n for n in names):
            raise ValueError("case names must be unique nonempty strings")
        config = ControlConfig(
            dealer.inventory_limit,
            study["inventory_step"],
            study["risk_aversion"],
            study["time_steps"],
            dealer.terminal_cost_per_unit,
        )
        cases, samples, curves, timings = [], [], [], []
        for specification in study["cases"]:
            if set(specification) != {
                "name",
                "cost_gap",
                "estimated_cost_gap",
                "volatility",
                "rates_per_side",
            }:
                raise ValueError("unexpected or missing robustness case fields")
            for key in ("cost_gap", "estimated_cost_gap"):
                HitRatioTarget(0.5, specification[key])
            rates = specification["rates_per_side"]
            if len(rates) != len(market.sizes):
                raise ValueError("case rates must match the request-size buckets")
            actual = replace(
                market,
                volatility=specification["volatility"],
                sizes=tuple(replace(b, rate_per_side=r) for b, r in zip(market.sizes, rates)),
                flows=(
                    market.flows[0],
                    replace(
                        market.flows[1],
                        cost_per_unit=market.flows[0].cost_per_unit + specification["cost_gap"],
                    ),
                ),
            )
            model = replace(
                actual,
                flows=(
                    actual.flows[0],
                    replace(
                        actual.flows[1],
                        cost_per_unit=actual.flows[0].cost_per_unit
                        + specification["estimated_cost_gap"],
                    ),
                ),
            )
            scoring = QualityTarget.from_costs(
                actual, 0.5, 0, sensitivity=study["quality_sensitivity"]
            )
            construction = QualityTarget.from_costs(
                model, 0.5, 0, sensitivity=study["quality_sensitivity"]
            )
            strengths = (
                study["strengths"]
                if specification["name"] == "baseline"
                else [max(study["strengths"])]
            )
            services = (
                study["services"]
                if specification["name"] == "baseline"
                else [study["robustness_service"]]
            )
            for strength in strengths:
                start = time.perf_counter()
                case, paths, points = compare_frontier(
                    actual,
                    dealer,
                    config,
                    scoring,
                    model,
                    construction.weights,
                    strength,
                    study["levels"],
                    services,
                    seed=scenario["seed"],
                    pilot_paths=study["pilot_paths"],
                    minimum_paths=study["minimum_paths"],
                    maximum_paths=study["maximum_paths"],
                    half_width=study["half_width"],
                    tolerance=study["tolerance"],
                    forward_steps=study["forward_steps"],
                )
                case["name"] = specification["name"]
                samples.extend(dict(case=case["name"], strength=strength, **row) for row in paths)
                curves.extend(dict(case=case["name"], **row) for row in points)
                timings.append(
                    dict(case=case["name"], strength=strength, seconds=time.perf_counter() - start)
                )
                cases.append(case)
                print(f"Matched {case['name']}, strength={strength:g}", flush=True)
        summary = dict(
            scope="Declared synthetic target-policy families at matched expected quality service; "
            "not a certified globally optimal frontier or a paper-table reproduction.",
            matching="First adjacent sampled crossing, bracketed bisection, no extrapolation. "
            "Weights are fixed within each comparison; construction and actual costs "
            "are recorded separately. Economic scores omit construction service penalties.",
            uncertainty="Pilot and final seeds are disjoint. Final budgets are fixed before "
            "validation, using paired PnL and economic variance and Student 95% widths. "
            "Reported intervals are marginal across dependent cases and metrics.",
            source_sha256=source_hash(),
            units=scenario["units"],
            cases=cases,
            environment=dict(
                python=platform.python_version(),
                numpy=np.__version__,
                scipy=scipy.__version__,
                matplotlib=matplotlib.__version__,
            ),
        )
        exports = {
            "config.json": json_text(scenario).encode(),
            "study.json": json_text(study).encode(),
            "summary.json": json_text(summary).encode(),
            "samples.csv": csv_text(samples).encode(),
            "curves.csv": csv_text(curves).encode(),
            "timings.json": json_text(
                dict(cases=timings, protocol="Single observed durations")
            ).encode(),
        }

        def save(figure, name):
            FigureCanvasAgg(figure)
            figure.tight_layout()
            buffer = io.BytesIO()
            figure.savefig(buffer, format="png", dpi=150)
            exports[name] = buffer.getvalue()

        figure = Figure(figsize=(11, 8))
        for axis, key, title in zip(
            figure.subplots(2, 2).ravel(),
            ("pnl", "economic_objective", "inventory_exposure", "flow_cost"),
            (
                "Expected net PnL",
                "PnL minus inventory risk",
                "Inventory exposure",
                "Actual flow costs",
            ),
        ):
            for strength in study["strengths"]:
                for name, color in (("raw", "C0"), ("quality", "C1")):
                    rows = [
                        row
                        for row in curves
                        if row["case"] == "baseline"
                        and row["strength"] == strength
                        and row["policy"] == name
                    ]
                    axis.plot(
                        [row[SERVICE] for row in rows],
                        [row[key] for row in rows],
                        color=color,
                        linestyle="-" if strength == max(study["strengths"]) else "--",
                        label=f"{name}, κ={strength:g}",
                    )
            risk = cases[0]["risk_only"]["forward"]
            axis.plot(risk[SERVICE], risk[key], "kD", label="Risk-only reference")
            axis.set(
                title=title,
                xlabel="Expected quality service",
                ylabel="Squared asset units × day"
                if key == "inventory_exposure"
                else scenario["units"]["cash"],
            )
            axis.grid(alpha=0.25)
            axis.legend(fontsize=8)
        figure.suptitle("Baseline target families, fixed reference weights; sampled range only")
        save(figure, "frontiers.png")

        selected = [case for case in cases if case["strength"] == max(study["strengths"])]
        primary = next(case for case in selected if case["name"] == "baseline")
        matches = [m for m in primary["matches"] if m["status"] == "matched"]
        figure = Figure(figsize=(11, 8))
        axes = figure.subplots(2, 2).ravel()
        for axis, key, title in zip(
            axes[:2],
            ("pnl", "economic_objective"),
            ("Paired net PnL difference", "Paired risk-adjusted PnL difference"),
        ):
            _differences_plot(axis, matches, [f"{m['desired_service']:.0%}" for m in matches], key)
            axis.set(
                title=title,
                xlabel="Matched expected quality service",
                ylabel=scenario["units"]["cash"],
            )
        for axis, flow in zip(axes[2:], market.flows):
            for name in ("raw", "quality"):
                values = [
                    m["policies"][name]["forward"]["by_flow"][flow.name]["size_weighted_service"]
                    for m in matches
                ]
                axis.plot(
                    [m["desired_service"] for m in matches],
                    [np.nan if value is None else value for value in values],
                    "o-",
                    label=name,
                )
            axis.set(
                title=flow.name + " flow service",
                xlabel="Matched expected quality service",
                ylabel="Original flow requested-volume fraction",
            )
            axis.grid(alpha=0.25)
            axis.legend(fontsize=8)
        figure.suptitle(f"Baseline matched outcomes, κ={primary['strength']:g}; quality minus raw")
        save(figure, "matched-outcomes.png")

        robust = [
            (case, match)
            for case in selected
            for match in case["matches"]
            if match["status"] == "matched"
            and match["desired_service"] == study["robustness_service"]
        ]
        figure = Figure(figsize=(12, 7))
        for axis, key in zip(figure.subplots(2, 1), ("pnl", "economic_objective")):
            _differences_plot(axis, [m for _, m in robust], [c["name"] for c, _ in robust], key)
            axis.set(title=key.replace("_", " "), ylabel=scenario["units"]["cash"])
        figure.suptitle(
            f"Quality minus raw at {study['robustness_service']:.0%} attained quality service"
        )
        save(figure, "robustness.png")

        all_matches = [
            (case, match)
            for case in selected
            for match in case["matches"]
            if match["status"] == "matched"
        ]
        labels = [f"{c['name']} {m['desired_service']:.0%}" for c, m in all_matches]
        figure = Figure(figsize=(12, 8))
        left, right = figure.subplots(2, 1)
        x = np.arange(len(all_matches))
        left.bar(
            x - 0.2,
            [m["absolute_pair_service_error"] for _, m in all_matches],
            0.4,
            label="Calibrated pair mismatch",
        )
        left.bar(
            x + 0.2,
            [m["fine_pair_service_error"] for _, m in all_matches],
            0.4,
            label="Mismatch after time refinement",
        )
        left.axhline(
            2 * study["tolerance"],
            color="k",
            linestyle="--",
            label="Twice per-policy matching tolerance",
        )
        left.set(ylabel="Expected quality service fraction", xticks=x, xticklabels=labels)
        right.bar(
            x - 0.2,
            [
                max(
                    abs(check["control_time_changes"]["economic_objective"])
                    for check in m["numerical_checks"].values()
                )
                for _, m in all_matches
            ],
            0.4,
            label="Maximum policy economic change, HJB refinement",
        )
        right.bar(
            x + 0.2,
            [
                (
                    m["paired_quality_minus_raw"]["economic_objective"]["upper"]
                    - m["paired_quality_minus_raw"]["economic_objective"]["lower"]
                )
                / 2
                for _, m in all_matches
            ],
            0.4,
            label="Final paired economic interval half-width",
        )
        right.set(ylabel=scenario["units"]["cash"], xticks=x, xticklabels=labels)
        for axis in (left, right):
            axis.tick_params(axis="x", labelrotation=20, labelsize=8)
            axis.grid(axis="y", alpha=0.25)
            axis.legend(fontsize=8)
        figure.suptitle("Matching error, fixed-target time refinement, and statistical precision")
        save(figure, "accuracy.png")
    except (ValueError, TypeError, KeyError, OSError, OverflowError, StopIteration) as error:
        parser.error(str(error))
    args.output_dir.mkdir(parents=True, exist_ok=True)
    for name, data in exports.items():
        (args.output_dir / name).write_bytes(data)


def _differences_plot(axis, matches, labels, key):
    for x, match in enumerate(matches):
        interval = match["paired_quality_minus_raw"][key]
        axis.errorbar(
            x,
            interval["mean"],
            yerr=[[interval["mean"] - interval["lower"]], [interval["upper"] - interval["mean"]]],
            fmt="o",
            color="C0",
            label="Final paired mean, 95% interval" if x == 0 else None,
        )
        axis.plot(
            x,
            match["forward_quality_minus_raw"][key],
            "kD",
            label="Forward difference" if x == 0 else None,
        )
    axis.axhline(0, color="grey", linestyle="--")
    axis.set(xticks=range(len(matches)), xticklabels=labels)
    axis.grid(axis="y", alpha=0.25)
    if matches:
        axis.legend(fontsize=8)


if __name__ == "__main__":
    main()
