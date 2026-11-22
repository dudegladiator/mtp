"""Compare fixed-spread and static-quote policies on one reproducible RFQ tape."""

import argparse
import hashlib
import io
import platform
from pathlib import Path

import matplotlib
import numpy as np
import scipy

from mtp.events import generate_tape
from mtp.policies import FixedSpread, static_quote
from mtp.reporting import (
    comparison_figure,
    csv_text,
    json_text,
    ledger_rows,
    source_hash,
    tape_rows,
)
from mtp.scenario import load_scenario
from mtp.simulation import run_simulation


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=Path("configs/single-bond.json"))
    parser.add_argument("--seed", type=int)
    parser.add_argument("--output-dir", type=Path, default=Path("results/single-bond"))
    args = parser.parse_args()
    try:
        config, market, dealer = load_scenario(args.config, args.seed)
        policies = {
            "fixed_spread": FixedSpread(config["fixed_offset"]),
            "static_quote": static_quote,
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
            "policies": {name: result.summary() for name, result in results.items()},
        }
        exports = {
            "config.json": json_text(config),
            "tape.csv": tape_csv,
            "summary.json": json_text(summary),
        }
        for name, result in results.items():
            exports[name.replace("_", "-") + ".csv"] = csv_text(ledger_rows(result, rows))
        figure = comparison_figure(results, config)
        image = io.BytesIO()
        figure.savefig(image, format="png", dpi=150)
    except (ValueError, TypeError, KeyError, OSError, OverflowError) as error:
        parser.error(str(error))

    args.output_dir.mkdir(parents=True, exist_ok=True)
    for name, contents in exports.items():
        (args.output_dir / name).write_text(contents, encoding="utf-8", newline="")
    (args.output_dir / "simulation.png").write_bytes(image.getvalue())
    print(json_text(summary))
    print(f"Results written to {args.output_dir}")


if __name__ == "__main__":
    main()
