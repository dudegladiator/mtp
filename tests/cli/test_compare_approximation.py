import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

from mtp.cli.compare_approximation import _figures
from mtp.events import Flow, MarketConfig, SizeBucket
from mtp.inventory_control import ControlConfig, solve_inventory
from mtp.quadratic_control import solve_quadratic


def inputs(tmp_path):
    config = json.loads(Path("configs/quadratic-comparison.json").read_text())
    config["market"]["sizes"] = [config["market"]["sizes"][0]]
    config["market"]["sizes"][0]["rate_per_side"] = 2
    config["dealer"]["inventory_limit"] = 2
    scenario = tmp_path / "scenario.json"
    scenario.write_text(json.dumps(config))
    study = json.loads(Path("configs/approximation-study.json").read_text())
    study.update(
        time_steps=40,
        paths=8,
        timing_repeats=1,
        cases=[dict(name="baseline", inventory_limit=2, horizon=1, drift=0)],
    )
    path = tmp_path / "study.json"
    path.write_text(json.dumps(study))
    return scenario, path


def run_command(scenario, study, output):
    return subprocess.run(
        [
            sys.executable,
            "-m",
            "mtp.cli.compare_approximation",
            "--config",
            str(scenario),
            "--study",
            str(study),
            "--output-dir",
            str(output),
        ],
        capture_output=True,
        text=True,
        timeout=30,
    )


def test_comparison_exports_matched_errors_objectives_replay_and_separate_timing(tmp_path):
    scenario, study = inputs(tmp_path)
    output = tmp_path / "output"
    result = run_command(scenario, study, output)
    assert result.returncode == 0, result.stderr
    assert {p.name for p in output.iterdir()} == {
        "config.json",
        "study.json",
        "summary.json",
        "quotes.csv",
        "samples.csv",
        "curves.npz",
        "comparison.png",
        "accuracy.png",
        "simulation.png",
        "timings.json",
    }
    summary = json.loads((output / "summary.json").read_text())
    case = summary["cases"]["baseline"]
    assert case["parameters"]["dealer"]["terminal_cost_per_unit"] == 0
    assert case["parameters"]["control"]["time_steps"] == 40
    assert case["paired_quadratic_minus_reference"]["objective"]["samples"] == 8
    assert case["errors"]["occupied_quote_rmse"] >= 0
    assert case["numerical_refinement"]["max_value_change"] >= 0
    for name in ("numerical_reference", "quadratic_approximation"):
        assert case["forward"][name]["max_mass_error"] < 1e-10
    timings = json.loads((output / "timings.json").read_text())
    assert timings["repeats"] == 1 and timings["warmups"] == 1
    assert timings["source_sha256"] == summary["source_sha256"]
    assert timings["numerical_reference"]["solve_seconds"]["median"] > 0
    with np.load(output / "curves.npz", allow_pickle=False) as archive:
        assert archive["baseline_reference_values"].shape[1] == 5
        assert archive["baseline_coefficients"].shape[1] == 3
    stable = {p.name: p.read_bytes() for p in output.iterdir() if p.name != "timings.json"}
    repeated = run_command(scenario, study, output)
    assert repeated.returncode == 0, repeated.stderr
    assert {p.name: p.read_bytes() for p in output.iterdir() if p.name != "timings.json"} == stable


@pytest.mark.parametrize("invalid", ["terminal", "paths", "time_steps", "cases"])
def test_invalid_comparison_inputs_preserve_existing_exports(tmp_path, invalid):
    scenario, study = inputs(tmp_path)
    config = json.loads(scenario.read_text())
    settings = json.loads(study.read_text())
    if invalid == "terminal":
        config["dealer"]["terminal_cost_per_unit"] = 0.1
    elif invalid == "paths":
        settings["paths"] = 1
    elif invalid == "time_steps":
        settings["time_steps"] = 3
    else:
        settings["cases"] *= 2
    scenario.write_text(json.dumps(config))
    study.write_text(json.dumps(settings))
    output = tmp_path / "output"
    output.mkdir()
    (output / "previous.txt").write_text("original")
    result = run_command(scenario, study, output)
    assert result.returncode == 2 and "Traceback" not in result.stderr
    assert {p.name: p.read_text() for p in output.iterdir()} == {"previous.txt": "original"}


def test_figures_select_an_admissible_size_when_the_first_bucket_cannot_trade():
    market = MarketConfig((SizeBucket(5, 0), SizeBucket(1, 2)), (Flow("standard", 1),))
    config = ControlConfig(2, time_steps=40)
    reference = solve_inventory(market, config)
    quadratic = solve_quadratic(market, config)
    units = dict(time="day", quantity="units", price="currency/unit", cash="currency")
    cases = {"small": dict(errors=dict(max_quote_error=0.1, occupied_quote_rmse=0.01))}
    _, accuracy = _figures(reference, quadratic, cases, units)
    assert "Size-1" in accuracy.axes[0].get_title()


def test_zero_arrival_study_exports_undefined_occupied_quote_error(tmp_path):
    scenario, study = inputs(tmp_path)
    config = json.loads(scenario.read_text())
    config["market"]["sizes"][0]["rate_per_side"] = 0
    scenario.write_text(json.dumps(config))
    output = tmp_path / "output"
    result = run_command(scenario, study, output)
    assert result.returncode == 0, result.stderr
    summary = json.loads((output / "summary.json").read_text())
    case = summary["cases"]["baseline"]
    assert case["errors"]["occupied_quote_rmse"] is None
    assert (output / "accuracy.png").stat().st_size > 0
    for policy in ("numerical_reference", "quadratic_approximation"):
        assert case["forward"][policy]["fills"] == 0
