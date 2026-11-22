"""Deterministic exports shared by RFQ replay and control experiments."""

import csv
import hashlib
import io
import json
from dataclasses import asdict
from pathlib import Path

from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure

from mtp.accounting import inventory_change, project_inventory
from mtp.events import EventTape
from mtp.inventory_control import ControlSolution
from mtp.simulation import SimulationResult


def json_text(value: dict) -> str:
    return json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n"


def csv_text(rows: list[dict]) -> str:
    stream = io.StringIO(newline="")
    fields = list(dict.fromkeys(key for row in rows for key in row))
    writer = csv.DictWriter(stream, fieldnames=fields)
    writer.writeheader()
    writer.writerows(rows)
    return stream.getvalue()


def source_hash() -> str:
    root = Path(__file__).resolve().parent
    digest = hashlib.sha256()
    for path in sorted(root.rglob("*.py")):
        digest.update(
            path.relative_to(root).as_posix().encode() + b"\0" + path.read_bytes() + b"\0"
        )
    return digest.hexdigest()


def tape_rows(tape: EventTape) -> list[dict]:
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


def ledger_rows(result: SimulationResult, tape_rows: list[dict]) -> list[dict]:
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


def comparison_figure(results: dict[str, SimulationResult], config: dict) -> Figure:
    figure = Figure(figsize=(12, 8))
    FigureCanvasAgg(figure)
    axes = figure.subplots(2, 2).ravel()
    first = next(iter(results.values()))
    times = [entry.time for entry in first.ledger]
    axes[0].plot(
        times, [entry.reference_price for entry in first.ledger], color="black", label="reference"
    )
    for index, (name, result) in enumerate(results.items()):
        color = f"C{index}"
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


def quote_rows(solution: ControlSolution, times) -> list[dict]:
    rows = []
    for time in times:
        for inventory in solution.inventories:
            for bucket in solution.market.sizes:
                for flow in solution.market.flows:
                    row = dict(
                        time=float(time),
                        inventory=float(inventory),
                        size=bucket.size,
                        flow=flow.name,
                    )
                    for side in ("bid", "ask"):
                        after = project_inventory(
                            float(inventory), inventory_change(side, bucket.size)
                        )
                        row[side + "_offset"] = (
                            solution.quote(time, float(inventory), side, bucket.size, flow.name)
                            if abs(after) <= solution.config.inventory_limit
                            else None
                        )
                    rows.append(row)
    return rows


def control_figure(solution: ControlSolution, config: dict) -> Figure:
    figure = Figure(figsize=(12, 5))
    FigureCanvasAgg(figure)
    values_axis, quotes_axis = figure.subplots(1, 2)
    heatmap = values_axis.pcolormesh(
        solution.times, solution.inventories, solution.values.T, shading="auto"
    )
    figure.colorbar(heatmap, ax=values_axis, label=f"Value correction ({config['units']['cash']})")
    values_axis.set_xlabel(f"Time ({config['units']['time']})")
    values_axis.set_ylabel(f"Inventory ({config['units']['quantity']})")
    values_axis.set_title("Finite-horizon value correction")
    first_flow = solution.market.flows[0].name
    rows = quote_rows(solution, [0])
    for index, bucket in enumerate(solution.market.sizes):
        selected = [row for row in rows if row["size"] == bucket.size and row["flow"] == first_flow]
        for side, style in (("bid", "-"), ("ask", "--")):
            quotes_axis.plot(
                [row["inventory"] for row in selected],
                [row[side + "_offset"] for row in selected],
                color=f"C{index}",
                linestyle=style,
                label=f"{side}, size {bucket.size}",
            )
    quotes_axis.set_xlabel(f"Inventory ({config['units']['quantity']})")
    quotes_axis.set_ylabel(f"Quote offset ({config['units']['price']})")
    quotes_axis.set_title(f"Initial quotes, flow {first_flow}")
    quotes_axis.grid(alpha=0.25)
    quotes_axis.legend(fontsize=8)
    figure.suptitle(f"Synthetic inventory control: gamma={solution.config.risk_aversion}")
    figure.tight_layout()
    return figure
