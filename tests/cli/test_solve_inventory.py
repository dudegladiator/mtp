import csv
import hashlib
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest


def inputs(tmp_path):
    config = json.loads(Path("configs/single-bond.json").read_text())
    config["market"].update(horizon=0.25, sizes=[config["market"]["sizes"][0]])
    config["market"]["sizes"][0]["rate_per_side"] = 2
    config["dealer"]["inventory_limit"] = 2
    scenario = tmp_path / "scenario.json"
    scenario.write_text(json.dumps(config))
    control = tmp_path / "control.json"
    control.write_text(json.dumps(dict(risk_aversion=0.2, inventory_step=1, time_steps=12)))
    return scenario, control


def command(scenario, control, output):
    return subprocess.run(
        [
            sys.executable,
            "-m",
            "mtp.cli.solve_inventory",
            "--config",
            str(scenario),
            "--control",
            str(control),
            "--output-dir",
            str(output),
        ],
        capture_output=True,
        text=True,
        timeout=30,
    )


def test_control_command_exports_replay_solution_refinement_and_repeatable_bytes(tmp_path):
    scenario, control = inputs(tmp_path)
    output = tmp_path / "results"
    result = command(scenario, control, output)
    assert result.returncode == 0, result.stderr
    assert {p.name for p in output.iterdir()} == {
        "config.json",
        "control.json",
        "summary.json",
        "tape.csv",
        "fixed-spread.csv",
        "static-quote.csv",
        "inventory-control.csv",
        "quotes.csv",
        "values.npz",
        "simulation.png",
        "control.png",
    }
    summary = json.loads((output / "summary.json").read_text())
    assert summary["tape_sha256"] == hashlib.sha256((output / "tape.csv").read_bytes()).hexdigest()
    assert summary["control"]["inventory_limit"] == 2
    assert summary["control"]["risk_aversion"] == 0.2
    assert summary["control"]["terminal_cost_per_unit"] == 0.01
    assert [x["time_steps"] for x in summary["refinement"]] == [12, 24, 48]
    assert (
        summary["refinement"][-1]["max_value_change"] < summary["refinement"][1]["max_value_change"]
    )
    with np.load(output / "values.npz", allow_pickle=False) as data:
        assert data["values"].shape == (13, 5)
        np.testing.assert_allclose(data["values"][-1], -0.01 * abs(data["inventories"]))
        assert summary["initial_value"] == data["values"][0, 2]
    with (output / "quotes.csv").open() as stream:
        quotes = list(csv.DictReader(stream))
    assert quotes[0]["ask_offset"] == ""
    assert quotes[-1]["bid_offset"] == ""
    for name, metrics in summary["policies"].items():
        assert metrics["objective"] == pytest.approx(
            metrics["pnl"] - 0.1 * metrics["inventory_exposure"]
        )
        assert metrics["pnl_reconciliation_error"] == pytest.approx(0, abs=1e-9)
    first = {path.name: path.read_bytes() for path in output.iterdir()}
    repeated = command(scenario, control, output)
    assert repeated.returncode == 0, repeated.stderr
    assert {path.name: path.read_bytes() for path in output.iterdir()} == first


@pytest.mark.parametrize(
    "change",
    [
        {"time_steps": 0},
        {"inventory_step": 0.3},
        {"time_steps": 1, "unused": 1},
    ],
)
def test_invalid_control_preserves_existing_exports(tmp_path, change):
    scenario, control = inputs(tmp_path)
    config = json.loads(control.read_text()) | change
    control.write_text(json.dumps(config))
    output = tmp_path / "results"
    output.mkdir()
    (output / "previous.json").write_text("{}")
    result = command(scenario, control, output)
    assert result.returncode == 2
    assert "Traceback" not in result.stderr
    assert {p.name: p.read_bytes() for p in output.iterdir()} == {"previous.json": b"{}"}
