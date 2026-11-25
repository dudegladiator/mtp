import json
import subprocess
import sys
from pathlib import Path

import pytest


@pytest.mark.parametrize("high_probability", [0.5, 0])
def test_quality_study_exports_common_scores_controls_and_repeatable_data(
    tmp_path, high_probability
):
    config = json.loads(Path("configs/flow-cost-scenario.json").read_text())
    config["market"]["sizes"] = config["market"]["sizes"][:1]
    config["market"]["flows"][1]["cost_per_unit"] = 0.8
    config["market"]["flows"][0]["probability"] = 1 - high_probability
    config["market"]["flows"][1]["probability"] = high_probability
    config["dealer"]["inventory_limit"] = 2
    config_path = tmp_path / "config.json"
    config_path.write_text(json.dumps(config))
    settings = dict(
        risk_aversion=0.03,
        inventory_step=1,
        time_steps=20,
        paths=4,
        target=0.2,
        strengths=[0, 5],
        quality_sensitivities=[0, 2],
    )
    study = tmp_path / "study.json"
    study.write_text(json.dumps(settings))
    output = tmp_path / "results"
    command = [
        sys.executable,
        "-m",
        "mtp.cli.compare_quality",
        "--config",
        str(config_path),
        "--study",
        str(study),
        "--output-dir",
        str(output),
    ]
    result = subprocess.run(command, capture_output=True, text=True, timeout=60)
    assert result.returncode == 0, result.stderr
    expected = {
        "config.json",
        "study.json",
        "summary.json",
        "samples.csv",
        "quotes.csv",
        "comparison.png",
        "flow-service.png",
        "quotes.png",
        "validation.png",
        "timings.json",
    }
    assert {p.name for p in output.iterdir()} == expected
    summary = json.loads((output / "summary.json").read_text())
    assert len(summary["cases"]) == 4
    assert "matched" in summary["scope"]
    for case in summary["cases"]:
        assert set(case["policies"]) == {"risk_only", "raw", "quality"}
        if high_probability == 0:
            assert all(
                p["forward"]["by_flow"]["high"]["size_weighted_service"] is None
                for p in case["policies"].values()
            )
        if case["quality_sensitivity"] == 0:
            assert abs(case["paired_quality_minus_raw"]["objective"]["mean"]) < 1e-10
    original = {p.name: p.read_bytes() for p in output.iterdir() if p.name != "timings.json"}
    result = subprocess.run(command, capture_output=True, text=True, timeout=60)
    assert result.returncode == 0, result.stderr
    assert original == {
        p.name: p.read_bytes() for p in output.iterdir() if p.name != "timings.json"
    }
    settings["quality_sensitivities"] = [-1]
    study.write_text(json.dumps(settings))
    result = subprocess.run(command, capture_output=True, text=True, timeout=60)
    assert result.returncode == 2 and "Traceback" not in result.stderr
    assert original == {
        p.name: p.read_bytes() for p in output.iterdir() if p.name != "timings.json"
    }
