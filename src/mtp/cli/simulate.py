"""Compare fixed-spread and static-quote policies on one reproducible RFQ tape."""

import argparse
import csv
import hashlib
import io
import json
import platform
from dataclasses import asdict
from pathlib import Path

import matplotlib
import numpy as np
import scipy
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure

from mtp.events import EventTape, Flow, MarketConfig, SizeBucket, generate_tape
from mtp.policies import FixedSpread, static_quote
from mtp.quotes import LogisticQuoteModel
from mtp.simulation import DealerConfig, SimulationResult, run_simulation


def _json(value: dict) -> str:
    return json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n"


def _csv(rows: list[dict]) -> str:
    stream = io.StringIO(newline="")
    fields = list(dict.fromkeys(key for row in rows for key in row))
    writer = csv.DictWriter(stream, fieldnames=fields)
    writer.writeheader()
    writer.writerows(rows)
    return stream.getvalue()


def _load(path: Path, seed_override: int | None) -> tuple[dict, MarketConfig, DealerConfig]:
    config = json.loads(path.read_text(encoding="utf-8"))
    required = {"scenario", "seed", "units", "market", "dealer", "fixed_offset"}
    if set(config) != required:
        raise ValueError("configuration must contain exactly: " + ", ".join(sorted(required)))
    if not isinstance(config["scenario"], str) or not config["scenario"]:
        raise ValueError("scenario must be a nonempty name")
    if set(config["units"]) != {"time", "quantity", "price", "cash"} or not all(
        isinstance(value, str) and value for value in config["units"].values()
    ):
        raise ValueError("units must name time, quantity, price, and cash")
    if seed_override is not None:
        config["seed"] = seed_override
    if type(config["seed"]) is not int or config["seed"] < 0:
        raise ValueError("seed must be a nonnegative integer")
    parameters = dict(config["market"])
    parameters["sizes"] = tuple(
        SizeBucket(**{**bucket, "fill_model": LogisticQuoteModel(**bucket["fill_model"])})
        for bucket in parameters["sizes"]
    )
    parameters["flows"] = tuple(Flow(**flow) for flow in parameters["flows"])
    market = MarketConfig(**parameters)
    dealer = DealerConfig(**config["dealer"])
    config["market"], config["dealer"] = asdict(market), asdict(dealer)
    return config, market, dealer


def _source_hash() -> str:
    root = Path(__file__).resolve().parents[1]
    digest = hashlib.sha256()
    for path in sorted(root.rglob("*.py")):
        digest.update(
            path.relative_to(root).as_posix().encode() + b"\0" + path.read_bytes() + b"\0"
        )
    return digest.hexdigest()


def _tape_rows(tape: EventTape) -> list[dict]:
    rows = [dict(event_index=0, time=0, kind="initial", reference_price=tape.market.initial_price)]
    for index, event in enumerate(tape.opportunities, start=1):
        rows.append(
            dict(event_index=index, kind="rfq", **asdict(event.request), fill_draw=event.fill_draw)
        )
    rows.append(
        dict(
            event_index=len(rows),
            time=tape.market.horizon,
            kind="terminal",
            reference_price=tape.terminal_price,
        )
    )
    # Initial and terminal rows have no request fields, even when the tape is empty.
    for row in rows:
        for key in ("side", "size", "flow", "fill_draw"):
            row.setdefault(key, None)
    return rows


def _ledger_rows(result: SimulationResult, tape_rows: list[dict]) -> list[dict]:
    rows = []
    for entry, request in zip(result.ledger, tape_rows):
        quote = None
        if entry.offset is not None:
            quote = (
                entry.reference_price - entry.offset
                if request["side"] == "bid"
                else entry.reference_price + entry.offset
            )
        rows.append(
            {
                **request,
                "offset": entry.offset,
                "quote_price": quote,
                "fill_probability": entry.fill_probability,
                "outcome": entry.outcome,
                "inventory": entry.state.inventory,
                "cash": entry.state.cash,
                "marked_wealth": entry.state.wealth(entry.reference_price),
                "pnl": entry.pnl,
                "spread_revenue": entry.spread_revenue,
                "flow_cost": entry.flow_cost,
                "price_pnl": entry.price_pnl,
                "terminal_cost": entry.terminal_cost,
                "inventory_exposure": entry.inventory_exposure,
            }
        )
    return rows


def _figure(results: dict[str, SimulationResult], config: dict) -> Figure:
    figure = Figure(figsize=(12, 8))
    FigureCanvasAgg(figure)
    axes = figure.subplots(2, 2).ravel()
    first = next(iter(results.values()))
    times = [entry.time for entry in first.ledger]
    axes[0].plot(
        times, [entry.reference_price for entry in first.ledger], color="black", label="reference"
    )
    for (name, result), color in zip(results.items(), ("tab:blue", "tab:orange")):
        label = name.replace("_", " ")
        for side, marker in (("bid", "v"), ("ask", "^")):
            entries = [
                entry
                for entry in result.ledger
                if entry.offset is not None and entry.opportunity.request.side == side
            ]
            quotes = [
                entry.reference_price + (-1 if side == "bid" else 1) * entry.offset
                for entry in entries
            ]
            axes[0].scatter(
                [entry.time for entry in entries],
                quotes,
                s=12,
                alpha=0.6,
                marker=marker,
                color=color,
                label=f"{label} {side}",
            )
        axes[1].step(
            times,
            [entry.state.inventory for entry in result.ledger],
            where="post",
            color=color,
            label=label,
        )
        axes[2].step(
            times,
            [entry.state.cash for entry in result.ledger],
            where="post",
            color=color,
            label=label,
        )
        axes[3].plot(times, [entry.pnl for entry in result.ledger], color=color, label=label)
    for bound in (-first.dealer.inventory_limit, first.dealer.inventory_limit):
        axes[1].axhline(bound, color="grey", linestyle=":", alpha=0.6)
    labels = [
        f"Reference and quote price ({config['units']['price']})",
        f"Inventory ({config['units']['quantity']})",
        f"Cash ({config['units']['cash']})",
        f"Net marked PnL ({config['units']['cash']})",
    ]
    for axis, label in zip(axes, labels):
        axis.set_xlabel(f"Time ({config['units']['time']})")
        axis.set_ylabel(label)
        axis.grid(alpha=0.25)
        axis.legend(fontsize=8)
    figure.suptitle(f"Synthetic RFQ replay: {config['scenario']}, seed {config['seed']}")
    figure.tight_layout()
    return figure


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=Path("configs/single-bond.json"))
    parser.add_argument("--seed", type=int)
    parser.add_argument("--output-dir", type=Path, default=Path("results/single-bond"))
    args = parser.parse_args()
    try:
        config, market, dealer = _load(args.config, args.seed)
        policies = {
            "fixed_spread": FixedSpread(config["fixed_offset"]),
            "static_quote": static_quote,
        }
        tape = generate_tape(market, config["seed"])
        results = {name: run_simulation(tape, policy, dealer) for name, policy in policies.items()}
        rows = _tape_rows(tape)
        tape_csv = _csv(rows)
        summary = {
            "scenario": config["scenario"],
            "scope": "Independently specified synthetic RFQ scenario",
            "seed": config["seed"],
            "units": config["units"],
            "source_sha256": _source_hash(),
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
            "config.json": _json(config),
            "tape.csv": tape_csv,
            "summary.json": _json(summary),
        }
        for name, result in results.items():
            exports[name.replace("_", "-") + ".csv"] = _csv(_ledger_rows(result, rows))
        figure = _figure(results, config)
        image = io.BytesIO()
        figure.savefig(image, format="png", dpi=150)
    except (ValueError, TypeError, KeyError, OSError, OverflowError) as error:
        parser.error(str(error))

    args.output_dir.mkdir(parents=True, exist_ok=True)
    for name, contents in exports.items():
        (args.output_dir / name).write_text(contents, encoding="utf-8", newline="")
    (args.output_dir / "simulation.png").write_bytes(image.getvalue())
    print(_json(summary))
    print(f"Results written to {args.output_dir}")


if __name__ == "__main__":
    main()
