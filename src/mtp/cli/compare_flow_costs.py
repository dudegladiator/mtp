"""Compare raw service targeting under heterogeneous costs and matched information."""

import argparse
import io
import json
import time
from dataclasses import replace
from pathlib import Path

from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure

from mtp.flow_comparison import compare_flows
from mtp.hit_ratio import HitRatioTarget
from mtp.inventory_control import ControlConfig
from mtp.reporting import csv_text, json_text, source_hash
from mtp.scenario import load_scenario


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=Path("configs/flow-cost-scenario.json"))
    parser.add_argument("--study", type=Path, default=Path("configs/flow-cost-study.json"))
    parser.add_argument("--output-dir", type=Path, default=Path("results/flow-cost-comparison"))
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
            "cost_gaps",
        }:
            raise ValueError("unexpected or missing flow study fields")
        if tuple(f.name for f in market.flows) != ("low", "high"):
            raise ValueError("scenario must declare low and high flows")
        if type(study["paths"]) is not int or study["paths"] < 2:
            raise ValueError("paths must be an integer >= 2")
        for field in ("strengths", "cost_gaps"):
            if not study[field] or len(set(study[field])) != len(study[field]):
                raise ValueError(field + " must be nonempty and unique")
            for value in study[field]:
                HitRatioTarget(study["target"], value)
        config = ControlConfig(
            dealer.inventory_limit,
            study["inventory_step"],
            study["risk_aversion"],
            study["time_steps"],
            dealer.terminal_cost_per_unit,
        )
        cases, samples, timings = [], [], []
        for gap in study["cost_gaps"]:
            actual = replace(
                market,
                flows=(
                    market.flows[0],
                    replace(market.flows[1], cost_per_unit=market.flows[0].cost_per_unit + gap),
                ),
            )
            for strength in study["strengths"]:
                start = time.perf_counter()
                case, rows = compare_flows(
                    actual,
                    dealer,
                    config,
                    HitRatioTarget(study["target"], strength),
                    scenario["seed"],
                    study["paths"],
                )
                case["cost_gap"] = gap
                timings.append(
                    dict(cost_gap=gap, strength=strength, seconds=time.perf_counter() - start)
                )
                samples.extend(dict(case=len(cases), **row) for row in rows)
                cases.append(case)
                print(f"Compared cost gap={gap:g}, strength={strength:g}", flush=True)
        summary = dict(
            scope=(
                "Controlled two-flow experiment; "
                "not a paper reproduction or matched-service frontier"
            ),
            source_sha256=source_hash(),
            units=scenario["units"],
            seeds=list(range(scenario["seed"], scenario["seed"] + study["paths"])),
            cases=cases,
        )
        exports = {
            "config.json": json_text(scenario).encode(),
            "study.json": json_text(study).encode(),
            "summary.json": json_text(summary).encode(),
            "samples.csv": csv_text(samples).encode(),
            "timings.json": json_text(
                dict(cases=timings, protocol="Single observed durations")
            ).encode(),
        }
        figure = Figure(figsize=(11, 8))
        FigureCanvasAgg(figure)
        selected = [c for c in cases if c["target"]["strength"] == max(study["strengths"])]
        for axis, metric, title in zip(
            figure.subplots(2, 2).ravel(),
            ("time_average_instantaneous_service", "pnl", "flow_cost", "objective"),
            ("Expected service", "Expected net PnL", "Charged flow costs", "Common objective"),
        ):
            for name in ("risk_only", "raw_unaware", "raw_informed"):
                axis.plot(
                    [c["cost_gap"] for c in selected],
                    [c["policies"][name]["forward"][metric] for c in selected],
                    marker="o",
                    label=name.replace("_", " "),
                )
            axis.set(
                title=title,
                xlabel="Cost gap (" + scenario["units"]["price"] + ")",
                ylabel="Requested-volume fraction"
                if metric == "time_average_instantaneous_service"
                else scenario["units"]["cash"],
            )
            axis.grid(alpha=0.25)
            axis.legend(fontsize=8)
        figure.suptitle(f"Actual costs held equal across policies; κ={max(study['strengths']):g}")
        figure.tight_layout()
        image = io.BytesIO()
        figure.savefig(image, format="png", dpi=150)
        exports["comparison.png"] = image.getvalue()
        figure = Figure(figsize=(11, 4))
        FigureCanvasAgg(figure)
        for axis, flow in zip(figure.subplots(1, 2), market.flows):
            for name in ("risk_only", "raw_unaware", "raw_informed"):
                axis.plot(
                    [c["cost_gap"] for c in selected],
                    [
                        c["policies"][name]["forward"]["by_flow"][flow.name][
                            "size_weighted_service"
                        ]
                        for c in selected
                    ],
                    marker="o",
                    label=name.replace("_", " "),
                )
            axis.set(
                title=flow.name + " flow service",
                xlabel="Cost gap (" + scenario["units"]["price"] + ")",
                ylabel="Ratio of expected volumes",
            )
            axis.grid(alpha=0.25)
            axis.legend(fontsize=8)
        figure.suptitle(f"Flow-level service at κ={max(study['strengths']):g}")
        figure.tight_layout()
        image = io.BytesIO()
        figure.savefig(image, format="png", dpi=150)
        exports["flow-service.png"] = image.getvalue()
    except (ValueError, TypeError, KeyError, OSError, OverflowError) as error:
        parser.error(str(error))
    args.output_dir.mkdir(parents=True, exist_ok=True)
    for name, data in exports.items():
        (args.output_dir / name).write_bytes(data)


if __name__ == "__main__":
    main()
