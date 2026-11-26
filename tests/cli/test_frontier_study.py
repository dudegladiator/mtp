import json
import subprocess
import sys
from pathlib import Path


def test_frontier_command_exports_repeatable_matches_and_retains_excluded_points(tmp_path):
    scenario = json.loads(Path("configs/quality-scenario.json").read_text())
    scenario["market"]["sizes"] = scenario["market"]["sizes"][:1]
    scenario["dealer"]["inventory_limit"] = 2
    config = tmp_path / "config.json"
    config.write_text(json.dumps(scenario))
    settings = dict(
        risk_aversion=0.03,
        inventory_step=1,
        time_steps=20,
        forward_steps=20,
        quality_sensitivity=2,
        strengths=[8],
        levels=[0.03, 0.3, 0.6],
        services=[0.2, 0.99],
        robustness_service=0.2,
        pilot_paths=4,
        minimum_paths=4,
        maximum_paths=8,
        half_width=1,
        tolerance=1e-4,
        cases=[
            dict(
                name="baseline", cost_gap=0, estimated_cost_gap=0, volatility=1, rates_per_side=[2]
            )
        ],
    )
    study = tmp_path / "study.json"
    study.write_text(json.dumps(settings))
    output = tmp_path / "output"
    command = [
        sys.executable,
        "-m",
        "mtp.cli.compare_frontiers",
        "--config",
        str(config),
        "--study",
        str(study),
        "--output-dir",
        str(output),
    ]
    result = subprocess.run(command, capture_output=True, text=True, timeout=90)
    assert result.returncode == 0, result.stderr
    expected = {
        "config.json",
        "study.json",
        "summary.json",
        "samples.csv",
        "curves.csv",
        "frontiers.png",
        "matched-outcomes.png",
        "robustness.png",
        "accuracy.png",
        "timings.json",
    }
    assert {p.name for p in output.iterdir()} == expected
    summary = json.loads((output / "summary.json").read_text())
    matched, excluded = summary["cases"][0]["matches"]
    assert excluded["status"] == "outside_overlap"
    assert matched["paired_quality_minus_raw"]["pnl"]["mean"] == 0
    assert set(matched["pilot_seeds"]).isdisjoint(matched["validation_seeds"])
    original = {p.name: p.read_bytes() for p in output.iterdir() if p.name != "timings.json"}
    result = subprocess.run(command, capture_output=True, text=True, timeout=90)
    assert result.returncode == 0, result.stderr
    assert original == {
        p.name: p.read_bytes() for p in output.iterdir() if p.name != "timings.json"
    }
    settings["half_width"] = 0
    study.write_text(json.dumps(settings))
    result = subprocess.run(command, capture_output=True, text=True, timeout=90)
    assert result.returncode == 2 and "Traceback" not in result.stderr
    assert original == {
        p.name: p.read_bytes() for p in output.iterdir() if p.name != "timings.json"
    }
