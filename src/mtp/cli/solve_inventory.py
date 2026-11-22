"""Solve single-bond control and replay three policies on a shared synthetic tape."""

import argparse
import hashlib
import io
import json
import platform
from dataclasses import asdict, replace
from pathlib import Path

import matplotlib
import numpy as np
import scipy

from mtp.events import generate_tape
from mtp.inventory_control import ControlConfig, solve_inventory
from mtp.policies import FixedSpread, InventoryPolicy, static_quote
from mtp.reporting import (
    comparison_figure,
    control_figure,
    csv_text,
    json_text,
    ledger_rows,
    quote_rows,
    source_hash,
    tape_rows,
)
from mtp.scenario import load_scenario
from mtp.simulation import run_simulation


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--config", type=Path, default=Path("configs/inventory-control-scenario.json")
    )
    parser.add_argument("--control", type=Path, default=Path("configs/inventory-control.json"))
    parser.add_argument("--seed", type=int)
    parser.add_argument("--output-dir", type=Path, default=Path("results/inventory-control"))
    args = parser.parse_args()
    try:
        config, market, dealer = load_scenario(args.config, args.seed)
        parameters = json.loads(args.control.read_text(encoding="utf-8"))
        if set(parameters) != {"risk_aversion", "inventory_step", "time_steps"}:
            raise ValueError(
                "control must contain exactly risk_aversion, inventory_step, time_steps"
            )
        control = ControlConfig(
            inventory_limit=dealer.inventory_limit,
            terminal_cost_per_unit=dealer.terminal_cost_per_unit,
            **parameters,
        )
        solution = solve_inventory(market, control)
        initial_value = solution.value_at(0, dealer.initial_inventory)
        refinements = []
        previous = None
        for factor in (1, 2, 4):
            current = (
                solution
                if factor == 1
                else solve_inventory(
                    market, replace(control, time_steps=control.time_steps * factor)
                )
            )
            quotes = np.array(
                [
                    row[key]
                    for row in quote_rows(current, [0])
                    for key in ("bid_offset", "ask_offset")
                    if row[key] is not None
                ]
            )
            value_change = quote_change = None
            if previous is not None:
                value_change = float(np.max(abs(previous[0].values - current.values[::2])))
                quote_change = float(np.max(abs(previous[1] - quotes))) if len(quotes) else 0.0
            refinements.append(
                {
                    "time_steps": current.config.time_steps,
                    "dt_total_rate": market.horizon / current.config.time_steps * market.total_rate,
                    "initial_value": current.value_at(0, dealer.initial_inventory),
                    "max_value_change": value_change,
                    "max_initial_quote_change": quote_change,
                }
            )
            previous = (current, quotes)
        policies = {
            "fixed_spread": FixedSpread(config["fixed_offset"]),
            "static_quote": static_quote,
            "inventory_control": InventoryPolicy(solution),
        }
        tape = generate_tape(market, config["seed"])
        results = {name: run_simulation(tape, policy, dealer) for name, policy in policies.items()}
        rows = tape_rows(tape)
        tape_csv = csv_text(rows)
        summary = {
            "scenario": config["scenario"],
            "scope": "Independently specified synthetic RFQ scenario",
            "seed": config["seed"],
            "units": config["units"],
            "source_sha256": source_hash(),
            "tape_sha256": hashlib.sha256(tape_csv.encode()).hexdigest(),
            "terminal_price": tape.terminal_price,
            "environment": {
                "python": platform.python_version(),
                "numpy": np.__version__,
                "scipy": scipy.__version__,
                "matplotlib": matplotlib.__version__,
            },
            "control": asdict(control),
            "initial_value": initial_value,
            "refinement": refinements,
            "policies": {
                name: result.summary(control.risk_aversion) for name, result in results.items()
            },
        }
        exports = {
            "config.json": json_text(config).encode(),
            "control.json": json_text(parameters).encode(),
            "tape.csv": tape_csv.encode(),
            "summary.json": json_text(summary).encode(),
            "quotes.csv": csv_text(
                quote_rows(solution, np.linspace(0, market.horizon, 5))
            ).encode(),
        }
        for name, result in results.items():
            exports[name.replace("_", "-") + ".csv"] = csv_text(ledger_rows(result, rows)).encode()
        archive = io.BytesIO()
        np.savez_compressed(
            archive, times=solution.times, inventories=solution.inventories, values=solution.values
        )
        exports["values.npz"] = archive.getvalue()
        for name, figure in (
            ("simulation.png", comparison_figure(results, config)),
            ("control.png", control_figure(solution, config)),
        ):
            image = io.BytesIO()
            figure.savefig(image, format="png", dpi=150)
            exports[name] = image.getvalue()
    except (ValueError, TypeError, KeyError, OSError, OverflowError) as error:
        parser.error(str(error))

    args.output_dir.mkdir(parents=True, exist_ok=True)
    for name, contents in exports.items():
        (args.output_dir / name).write_bytes(contents)
    print(json_text(summary))
    print(f"Results written to {args.output_dir}")


if __name__ == "__main__":
    main()
