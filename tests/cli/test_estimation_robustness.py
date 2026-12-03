import csv
import json
import subprocess
import sys
from pathlib import Path


def run(config, study, output):
    return subprocess.run(
        [
            sys.executable,
            "-m",
            "mtp.cli.compare_estimation_robustness",
            "--config",
            str(config),
            "--study",
            str(study),
            "--output-dir",
            str(output),
        ],
        capture_output=True,
        text=True,
        timeout=90,
    )


def test_estimation_robustness_exports_repeatable_forward_sweep_and_safe_errors(tmp_path):
    scenario = json.loads(Path("configs/quality-scenario.json").read_text())
    scenario["market"]["sizes"] = scenario["market"]["sizes"][:1]
    scenario["market"]["flows"][1]["cost_per_unit"] = 0
    scenario["dealer"]["inventory_limit"] = 2
    config = tmp_path / "config.json"
    config.write_text(json.dumps(scenario))
    settings = dict(
        risk_aversion=0.03,
        inventory_step=1,
        time_steps=20,
        forward_steps=20,
        quality_sensitivity=2,
        strength=8,
        levels=[0.03, 0.3, 0.6],
        service=0.2,
        estimated_high_costs=[0, 0.4],
        tolerance=1e-4,
    )
    study = tmp_path / "study.json"
    study.write_text(json.dumps(settings))
    output = tmp_path / "output"

    result = run(config, study, output)
    assert result.returncode == 0, result.stderr
    expected = {
        "config.json",
        "study.json",
        "summary.json",
        "sweep.csv",
        "estimation-robustness.png",
        "timings.json",
    }
    assert {path.name for path in output.iterdir()} == expected
    summary = json.loads((output / "summary.json").read_text())
    assert summary["actual_high_cost"] == 0
    assert summary["break_even_crossings"][0] == {
        "kind": "exact_sample",
        "bracket": [0, 0],
        "differences": [0, 0],
        "interpolated_estimate": 0,
    }
    assert "not a paper reproduction" in summary["scope"]
    with (output / "sweep.csv").open(newline="") as stream:
        rows = list(csv.DictReader(stream))
    assert [float(row["estimated_high_cost"]) for row in rows] == [0, 0.4]
    assert float(rows[0]["economic_difference"]) == 0

    original = {
        path.name: path.read_bytes() for path in output.iterdir() if path.name != "timings.json"
    }
    result = run(config, study, output)
    assert result.returncode == 0, result.stderr
    assert original == {
        path.name: path.read_bytes() for path in output.iterdir() if path.name != "timings.json"
    }

    settings["estimated_high_costs"] = [0.4, 0.4]
    study.write_text(json.dumps(settings))
    result = run(config, study, output)
    assert result.returncode == 2 and "Traceback" not in result.stderr
    assert original == {
        path.name: path.read_bytes() for path in output.iterdir() if path.name != "timings.json"
    }
