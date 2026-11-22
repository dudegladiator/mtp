import csv
import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pytest


def run_command(config, output, *arguments):
    return subprocess.run(
        [
            sys.executable,
            "-m",
            "mtp.cli.simulate",
            "--config",
            str(config),
            "--output-dir",
            str(output),
            *arguments,
        ],
        capture_output=True,
        text=True,
        timeout=30,
    )


def test_complete_simulation_exports_shared_tape_and_reconciled_policy_ledgers(tmp_path):
    config = Path("configs/single-bond.json")
    output = tmp_path / "results"
    result = run_command(config, output, "--seed", "42")

    assert result.returncode == 0, result.stderr
    assert {path.name for path in output.iterdir()} == {
        "config.json",
        "tape.csv",
        "fixed-spread.csv",
        "static-quote.csv",
        "summary.json",
        "simulation.png",
    }
    saved_config = json.loads((output / "config.json").read_text())
    summary = json.loads((output / "summary.json").read_text())
    assert saved_config["seed"] == summary["seed"] == 42
    assert summary["scope"] == "Independently specified synthetic RFQ scenario"
    assert len(summary["source_sha256"]) == 64
    assert summary["tape_sha256"] == hashlib.sha256((output / "tape.csv").read_bytes()).hexdigest()
    with (output / "tape.csv").open() as stream:
        tape = list(csv.DictReader(stream))
    assert len(tape) > 2

    for policy, filename in [
        ("fixed_spread", "fixed-spread.csv"),
        ("static_quote", "static-quote.csv"),
    ]:
        with (output / filename).open() as stream:
            rows = list(csv.DictReader(stream))
        assert len(rows) == len(tape)
        cash = saved_config["dealer"]["initial_cash"]
        inventory = saved_config["dealer"]["initial_inventory"]
        requested = filled = 0
        costs = {flow["name"]: flow["cost_per_unit"] for flow in saved_config["market"]["flows"]}
        for row, request in zip(rows, tape):
            assert row["time"] == request["time"]
            assert row["reference_price"] == request["reference_price"]
            assert row["fill_draw"] == request["fill_draw"]
            if row["outcome"] not in ("initial", "terminal"):
                size = float(row["size"])
                requested += size
                if row["outcome"] == "filled":
                    quantity = size if row["side"] == "bid" else -size
                    inventory += quantity
                    cash -= quantity * float(row["quote_price"]) + size * costs[row["flow"]]
                    filled += size
            assert float(row["inventory"]) == inventory
            assert float(row["cash"]) == pytest.approx(cash)
            assert abs(inventory) <= saved_config["dealer"]["inventory_limit"]
        metrics = summary["policies"][policy]
        assert metrics["requested_volume"] == requested
        assert metrics["filled_volume"] == filled
        assert metrics["final_cash"] == pytest.approx(cash)
        assert metrics["pnl_reconciliation_error"] == pytest.approx(0, abs=1e-9)
        assert float(rows[-1]["pnl"]) == pytest.approx(metrics["pnl"])
    assert (output / "simulation.png").read_bytes().startswith(b"\x89PNG\r\n\x1a\n")

    first = {path.name: path.read_bytes() for path in output.iterdir()}
    repeated = run_command(config, output, "--seed", "42")
    assert repeated.returncode == 0, repeated.stderr
    assert {path.name: path.read_bytes() for path in output.iterdir()} == first


def test_empty_scenario_marks_terminal_inventory_and_exports_null_hit_ratios(tmp_path):
    config = json.loads(Path("configs/single-bond.json").read_text())
    for bucket in config["market"]["sizes"]:
        bucket["rate_per_side"] = 0
    config["market"].update(drift=2, volatility=0)
    config["dealer"].update(initial_inventory=2, initial_cash=100, terminal_cost_per_unit=0.5)
    path = tmp_path / "empty.json"
    path.write_text(json.dumps(config))
    output = tmp_path / "output"

    result = run_command(path, output)

    assert result.returncode == 0, result.stderr
    summary = json.loads((output / "summary.json").read_text())
    for metrics in summary["policies"].values():
        assert metrics["opportunities"] == 0
        assert metrics["size_weighted_hit_ratio"] is None
        assert metrics["pnl"] == pytest.approx(3)


@pytest.mark.parametrize("invalid", ["volatility", "seed", "unknown"])
def test_invalid_scenario_preserves_existing_exports(tmp_path, invalid):
    config = json.loads(Path("configs/single-bond.json").read_text())
    if invalid == "volatility":
        config["market"]["volatility"] = -1
    elif invalid == "seed":
        config["seed"] = -1
    else:
        config["unused_parameter"] = 5
    path = tmp_path / "invalid.json"
    path.write_text(json.dumps(config))
    output = tmp_path / "existing"
    output.mkdir()
    (output / "previous.json").write_text("{}")

    result = run_command(path, output)

    assert result.returncode == 2, result.stderr
    assert "Traceback" not in result.stderr
    assert {file.name: file.read_bytes() for file in output.iterdir()} == {"previous.json": b"{}"}
