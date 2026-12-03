"""Sweep supplied flow-cost estimates at matched attained quality service."""

import argparse
import io
import json
import math
import platform
import time
from pathlib import Path

import matplotlib
import numpy as np
import scipy
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure

from mtp.estimation_robustness import break_even_crossings, match_estimation_point
from mtp.hit_ratio import HitRatioTarget
from mtp.inventory_control import ControlConfig
from mtp.reporting import csv_text, json_text, source_hash
from mtp.scenario import load_scenario


def _row(result):
    row = {
        key: result[key]
        for key in (
            "estimated_high_cost",
            "estimation_error",
            "desired_service",
            "status",
        )
    }
    if result["status"] != "matched":
        row["reason"] = result["reason"]
        return row
    row["pair_service_error"] = result["absolute_pair_service_error"]
    differences = result["forward_quality_minus_raw"]
    row.update(
        pnl_difference=differences["pnl"],
        economic_difference=differences["economic_objective"],
        flow_cost_difference=differences["flow_cost"],
        inventory_exposure_difference=differences["inventory_exposure"],
    )
    for name in ("raw", "quality"):
        forward = result["policies"][name]["forward"]
        row.update(
            {
                name + "_pnl": forward["pnl"],
                name + "_economic_objective": forward["economic_objective"],
                name + "_flow_cost": forward["flow_cost"],
                name + "_inventory_exposure": forward["inventory_exposure"],
                name + "_quality_service": forward["time_average_instantaneous_service"],
                name + "_raw_service": forward["raw_time_average_instantaneous_service"],
                name + "_low_flow_service": forward["by_flow"]["low"]["size_weighted_service"],
                name + "_high_flow_service": forward["by_flow"]["high"]["size_weighted_service"],
            }
        )
    return row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=Path("configs/frontier-scenario.json"))
    parser.add_argument(
        "--study", type=Path, default=Path("configs/estimation-robustness-study.json")
    )
    parser.add_argument("--output-dir", type=Path, default=Path("results/estimation-robustness"))
    args = parser.parse_args()
    try:
        scenario, market, dealer = load_scenario(args.config, None)
        study = json.loads(args.study.read_text())
        if set(study) != {
            "risk_aversion",
            "inventory_step",
            "time_steps",
            "forward_steps",
            "quality_sensitivity",
            "strength",
            "levels",
            "service",
            "estimated_high_costs",
            "tolerance",
        }:
            raise ValueError("unexpected or missing estimation robustness study fields")
        if tuple(flow.name for flow in market.flows) != ("low", "high"):
            raise ValueError("scenario must declare low and high flows")
        HitRatioTarget(study["service"], study["strength"])
        if study["strength"] == 0:
            raise ValueError("estimation robustness strength must be positive")
        if not math.isfinite(study["tolerance"]) or study["tolerance"] <= 0:
            raise ValueError("tolerance must be finite and positive")
        if type(study["forward_steps"]) is not int or study["forward_steps"] < 1:
            raise ValueError("forward_steps must be a positive integer")
        levels = study["levels"]
        if len(levels) < 2 or any(a >= b for a, b in zip(levels, levels[1:])):
            raise ValueError("levels must be strictly increasing with at least two values")
        estimates = study["estimated_high_costs"]
        if (
            not estimates
            or any(not math.isfinite(value) or value < 0 for value in estimates)
            or any(a >= b for a, b in zip(estimates, estimates[1:]))
        ):
            raise ValueError("estimated_high_costs must be finite, nonnegative and increasing")
        config = ControlConfig(
            dealer.inventory_limit,
            study["inventory_step"],
            study["risk_aversion"],
            study["time_steps"],
            dealer.terminal_cost_per_unit,
        )
        cases, timings = [], []
        for estimate in estimates:
            start = time.perf_counter()
            case = match_estimation_point(
                market,
                dealer,
                config,
                estimated_high_cost=estimate,
                quality_sensitivity=study["quality_sensitivity"],
                strength=study["strength"],
                levels=levels,
                desired_service=study["service"],
                tolerance=study["tolerance"],
                forward_steps=study["forward_steps"],
            )
            cases.append(case)
            timings.append(dict(estimated_high_cost=estimate, seconds=time.perf_counter() - start))
            print(f"Matched estimated high-flow cost={estimate:g}", flush=True)
        rows = [_row(case) for case in cases]
        crossings = (
            break_even_crossings(
                [
                    (row["estimated_high_cost"], row["economic_difference"])
                    for row in rows
                    if row["status"] == "matched"
                ]
            )
            if any(row["status"] == "matched" for row in rows)
            else []
        )
        summary = dict(
            scope=(
                "Additional declared synthetic estimation-robustness analysis; "
                "not a paper reproduction, empirical study, or new robust controller."
            ),
            matching=(
                "Raw and quality target families are matched to one attained expected quality "
                "service under fixed actual-cost reference weights; no extrapolation."
            ),
            crossing_definition=(
                "Break-even results retain exact sampled zeros and adjacent sign-change brackets. "
                "Linear interpolation is descriptive within a bracket, not an exact or "
                "statistically significant threshold."
            ),
            actual_high_cost=market.flows[1].cost_per_unit,
            service=study["service"],
            strength=study["strength"],
            break_even_crossings=crossings,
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
            "sweep.csv": csv_text(rows).encode(),
            "timings.json": json_text(
                dict(cases=timings, protocol="Single observed durations")
            ).encode(),
        }
        figure = Figure(figsize=(11, 8))
        top, bottom = figure.subplots(2, 1)
        matched = [row for row in rows if row["status"] == "matched"]
        x = [row["estimation_error"] for row in matched]
        top.plot(x, [row["pnl_difference"] for row in matched], "o-", label="Net PnL")
        top.plot(
            x,
            [row["economic_difference"] for row in matched],
            "s-",
            label="PnL minus inventory risk",
        )
        top.axhline(0, color="grey", linestyle="--")
        top.axvline(0, color="black", linestyle=":", label="Correct estimate")
        for crossing in crossings:
            top.axvline(
                crossing["interpolated_estimate"] - market.flows[1].cost_per_unit,
                color="C3",
                linestyle="--",
                alpha=0.7,
            )
        top.set(ylabel=scenario["units"]["cash"], title="Quality minus raw forward economics")
        for name, marker in (("raw", "o"), ("quality", "s")):
            bottom.plot(
                x,
                [row[name + "_high_flow_service"] for row in matched],
                marker + "-",
                label=name + " high-flow service",
            )
        bottom.axvline(0, color="black", linestyle=":", label="Correct estimate")
        bottom.set(
            xlabel="Supplied high-flow cost minus true high-flow cost",
            ylabel="Original high-flow requested-volume fraction",
            title="Costly-flow service allocation",
        )
        for axis in (top, bottom):
            axis.grid(alpha=0.25)
            axis.legend(fontsize=8)
        figure.suptitle(
            f"Estimation robustness at {study['service']:.0%} attained quality service, "
            f"κ={study['strength']:g}"
        )
        FigureCanvasAgg(figure)
        figure.tight_layout()
        buffer = io.BytesIO()
        figure.savefig(buffer, format="png", dpi=150)
        exports["estimation-robustness.png"] = buffer.getvalue()
    except (ValueError, TypeError, KeyError, OSError, OverflowError) as error:
        parser.error(str(error))
    args.output_dir.mkdir(parents=True, exist_ok=True)
    for name, data in exports.items():
        (args.output_dir / name).write_bytes(data)


if __name__ == "__main__":
    main()
