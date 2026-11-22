"""Validate RFQ policy expectations and compare G2017 Model B with PDF markers."""

import argparse
import csv
import hashlib
import io
import json
import platform
from dataclasses import asdict, replace
from pathlib import Path

import matplotlib
import numpy as np
import scipy
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure

from mtp.events import generate_tape
from mtp.exponential_control import ExponentialConfig, solve_exponential
from mtp.forward import evaluate_policy
from mtp.inventory_control import ControlConfig, solve_inventory
from mtp.policies import FixedSpread, InventoryPolicy, static_quote
from mtp.reporting import csv_text, json_text, source_hash
from mtp.scenario import load_scenario
from mtp.simulation import run_simulation
from mtp.statistics import mean_interval

_METRICS = (
    "pnl",
    "objective",
    "inventory_exposure",
    "fills",
    "filled_volume",
    "final_inventory",
    "terminal_cost",
    "spread_revenue",
    "flow_cost",
    "price_pnl",
    "requested_volume",
)


def _validation_figure(policies: dict, paths: int) -> Figure:
    figure = Figure(figsize=(11, 4))
    FigureCanvasAgg(figure)
    for axis, key in zip(figure.subplots(1, 2), ("pnl", "inventory_exposure")):
        for index, values in enumerate(policies.values()):
            sample = values["monte_carlo"][key]
            axis.errorbar(
                sample["mean"],
                index - 0.1,
                xerr=[[sample["mean"] - sample["lower"]], [sample["upper"] - sample["mean"]]],
                fmt="o",
                color="C0",
                capsize=4,
                label="Monte Carlo 95% interval" if index == 0 else None,
            )
            axis.scatter(
                values["forward"][key],
                index + 0.1,
                marker="D",
                color="black",
                label="Forward expectation" if index == 0 else None,
            )
        axis.set_yticks(range(len(policies)), [name.replace("_", " ") for name in policies])
        axis.set_xlabel(
            "Net PnL (currency)"
            if key == "pnl"
            else "Squared inventory exposure (units squared × day)"
        )
        axis.grid(alpha=0.25)
        axis.legend(fontsize=8)
    figure.suptitle(f"Independent forward validation: {paths} seeded paths")
    figure.tight_layout()
    return figure


def _paper_figure(rows: list[dict], *, terminal_cost_per_unit: float) -> Figure:
    figure = Figure(figsize=(10, 4))
    FigureCanvasAgg(figure)
    for axis, side in zip(figure.subplots(1, 2), ("bid", "ask")):
        points = [r for r in rows if r["side"] == side]
        q = [r["inventory_lots"] for r in points]
        axis.errorbar(
            q,
            [r["reference_offset"] for r in points],
            yerr=[r["uncertainty"] for r in points],
            fmt="o",
            color="black",
            capsize=3,
            label="PDF Model B circles",
        )
        axis.plot(q, [r["calculated_offset"] for r in points], color="C1", label="Radau reference")
        axis.set_title(f"G2017 Figure {8 if side == 'bid' else 9}: {side}")
        axis.set_xlabel("Inventory / request size")
        axis.set_ylabel("Offset (dollars per dollar face)")
        axis.grid(alpha=0.25)
        axis.legend(fontsize=8)
    figure.suptitle(
        f"Published-parameter reconstruction, terminal cost = {terminal_cost_per_unit:g} per unit"
    )
    figure.tight_layout()
    return figure


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--config", type=Path, default=Path("configs/inventory-control-scenario.json")
    )
    parser.add_argument("--control", type=Path, default=Path("configs/inventory-control.json"))
    parser.add_argument("--gueant-config", type=Path, default=Path("configs/gueant-2017.json"))
    parser.add_argument("--reference-data", type=Path, default=Path("data/gueant-2017"))
    parser.add_argument("--paths", type=int, default=512)
    parser.add_argument("--seed", type=int)
    parser.add_argument("--output-dir", type=Path, default=Path("results/baseline-validation"))
    args = parser.parse_args()
    try:
        if args.paths < 2:
            raise ValueError("paths must be at least two for confidence intervals")
        config, market, dealer = load_scenario(args.config, args.seed)
        parameters = json.loads(args.control.read_text())
        control = ControlConfig(
            inventory_limit=dealer.inventory_limit,
            terminal_cost_per_unit=dealer.terminal_cost_per_unit,
            **parameters,
        )
        solution = solve_inventory(market, control)
        policies = {
            "fixed_spread": FixedSpread(config["fixed_offset"]),
            "static_quote": static_quote,
            "inventory_control": InventoryPolicy(solution),
        }
        forward = {
            name: evaluate_policy(
                market,
                policy,
                dealer,
                risk_aversion=control.risk_aversion,
                inventory_step=control.inventory_step,
                time_steps=60,
            )
            for name, policy in policies.items()
        }
        samples = []
        seeds = list(range(config["seed"], config["seed"] + args.paths))
        for index, seed in enumerate(seeds):
            tape = generate_tape(market, seed)
            for name, policy in policies.items():
                metrics = run_simulation(tape, policy, dealer).summary(control.risk_aversion)
                samples.append(
                    dict(seed=seed, policy=name, **{key: metrics[key] for key in _METRICS})
                )
            if (index + 1) % 64 == 0:
                print(f"Simulated {index + 1}/{args.paths} common tapes", flush=True)
        comparison = {}
        for name in policies:
            expected = forward[name].summary()
            estimates = {}
            for key in _METRICS:
                interval = mean_interval([row[key] for row in samples if row["policy"] == name])
                error = interval["mean"] - expected[key]
                estimates[key] = interval | dict(
                    forward_error=error,
                    standardized_error=error / interval["standard_error"]
                    if interval["standard_error"]
                    else None,
                )
            refined = evaluate_policy(
                market,
                policies[name],
                dealer,
                risk_aversion=control.risk_aversion,
                inventory_step=control.inventory_step,
                time_steps=120,
                rtol=1e-9,
                atol=1e-11,
            ).summary()
            comparison[name] = dict(
                forward=expected,
                monte_carlo=estimates,
                forward_refinement_changes={
                    key: abs(refined[key] - expected[key]) for key in _METRICS
                },
            )
        paired = {}
        for key in ("pnl", "objective", "inventory_exposure"):
            left = [row[key] for row in samples if row["policy"] == "inventory_control"]
            right = [row[key] for row in samples if row["policy"] == "static_quote"]
            paired[key] = mean_interval(np.array(left) - right)

        paper_config = ExponentialConfig(**json.loads(args.gueant_config.read_text()))
        paper = solve_exponential(paper_config)
        refined = solve_exponential(paper_config, time_steps=240, rtol=1e-10, atol=1e-9)
        sensitivity = solve_exponential(
            replace(paper_config, terminal_cost_per_unit=1 / paper_config.decay)
        )
        reference = args.reference_data / "model-b-markers.csv"
        with reference.open() as stream:
            markers = list(csv.DictReader(stream))
        paper_rows = []
        for row in markers:
            lots = int(row["inventory_lots"])
            index = lots + len(paper.inventories) // 2
            if row["side"] not in ("bid", "ask") or not 0 <= index < len(paper.inventories):
                raise ValueError("reference marker must specify a valid side and inventory")
            actual = (paper.bid_offsets if row["side"] == "bid" else paper.ask_offsets)[0, index]
            if not np.isfinite(actual):
                raise ValueError("reference marker requests an inadmissible boundary quote")
            paper_rows.append(
                dict(
                    side=row["side"],
                    inventory_lots=lots,
                    reference_offset=float(row["offset"]),
                    calculated_offset=float(actual),
                    error=float(actual) - float(row["offset"]),
                    uncertainty=float(row["uncertainty"]),
                )
            )
        paper_summary = dict(
            source="arXiv:1605.01862v5, Section 6, Figures 8 and 9, Model B circles",
            status="Published-parameter reconstruction with declared terminal cost",
            terminal_cost_assumption=paper_config.terminal_cost_per_unit,
            extraction=json.loads((args.reference_data / "extraction.json").read_text()),
            marker_sha256=hashlib.sha256(reference.read_bytes()).hexdigest(),
            markers=len(markers),
            max_marker_error=max(abs(row["error"]) for row in paper_rows),
            max_refined_quote_change=float(
                np.nanmax(abs(paper.bid_offsets - refined.bid_offsets[::2]))
            ),
            alternative_terminal_cost=1 / paper_config.decay,
            max_initial_terminal_cost_sensitivity=float(
                np.nanmax(abs(paper.bid_offsets[0] - sensitivity.bid_offsets[0]))
            ),
            solver=dict(method="Radau", time_steps=120, rtol=1e-8, atol=1e-7),
        )
        summary = dict(
            scope="Synthetic logistic expectation validation and separate G2017 reconstruction",
            scenario=config["scenario"],
            units=config["units"],
            paths=args.paths,
            seeds=seeds,
            source_sha256=source_hash(),
            environment=dict(
                python=platform.python_version(),
                numpy=np.__version__,
                scipy=scipy.__version__,
                matplotlib=matplotlib.__version__,
            ),
            control=asdict(control),
            forward_solver=dict(method="DOP853", time_steps=60, rtol=1e-8, atol=1e-10),
            hjb_initial_value=solution.value_at(0, dealer.initial_inventory),
            policies=comparison,
            paired_inventory_control_minus_static_quote=paired,
            gueant_2017=paper_summary,
        )
        exports = {
            "config.json": json_text(config).encode(),
            "control.json": json_text(parameters).encode(),
            "gueant-config.json": json_text(asdict(paper_config)).encode(),
            "summary.json": json_text(summary).encode(),
            "samples.csv": csv_text(samples).encode(),
            "gueant-quotes.csv": csv_text(paper_rows).encode(),
        }
        archive = io.BytesIO()
        np.savez_compressed(
            archive,
            times=next(iter(forward.values())).times,
            inventories=next(iter(forward.values())).inventories,
            **{name: result.probabilities for name, result in forward.items()},
        )
        exports["forward.npz"] = archive.getvalue()
        for filename, figure in (
            ("validation.png", _validation_figure(comparison, args.paths)),
            (
                "gueant-model-b.png",
                _paper_figure(
                    paper_rows, terminal_cost_per_unit=paper_config.terminal_cost_per_unit
                ),
            ),
        ):
            image = io.BytesIO()
            figure.savefig(image, format="png", dpi=150)
            exports[filename] = image.getvalue()
    except (ValueError, TypeError, KeyError, OSError, OverflowError) as error:
        parser.error(str(error))
    args.output_dir.mkdir(parents=True, exist_ok=True)
    for filename, content in exports.items():
        (args.output_dir / filename).write_bytes(content)
    print(f"Validation results written to {args.output_dir}")


if __name__ == "__main__":
    main()
