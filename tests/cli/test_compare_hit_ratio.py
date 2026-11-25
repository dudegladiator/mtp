import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

from mtp.cli.compare_hit_ratio import _comparison
from mtp.events import Flow, MarketConfig, SizeBucket
from mtp.hit_ratio import HitRatioTarget
from mtp.inventory_control import ControlConfig, solve_inventory
from mtp.service_control import solve_service_control, solve_service_quadratic


def inputs(tmp_path):
    config = json.loads(Path("configs/hit-ratio-scenario.json").read_text())
    config["market"]["sizes"] = config["market"]["sizes"][:1]
    config["market"]["sizes"][0]["rate_per_side"] = 2
    config["dealer"]["inventory_limit"] = 2
    path = tmp_path / "scenario.json"
    path.write_text(json.dumps(config))
    study = json.loads(Path("configs/hit-ratio-study.json").read_text())
    study.update(paths=8, time_steps=40, target_levels=[0.2], strengths=[0, 5])
    settings = tmp_path / "study.json"
    settings.write_text(json.dumps(study))
    return path, settings


def run_command(config, study, output):
    return subprocess.run(
        [
            sys.executable,
            "-m",
            "mtp.cli.compare_hit_ratio",
            "--config",
            str(config),
            "--study",
            str(study),
            "--output-dir",
            str(output),
        ],
        capture_output=True,
        text=True,
        timeout=45,
    )


def test_study_exports_matched_objectives_service_refinement_and_repeatable_data(tmp_path):
    config, study = inputs(tmp_path)
    output = tmp_path / "output"
    result = run_command(config, study, output)
    assert result.returncode == 0, result.stderr
    assert {p.name for p in output.iterdir()} == {
        "config.json",
        "study.json",
        "summary.json",
        "samples.csv",
        "quotes.csv",
        "controls.npz",
        "comparison.png",
        "tradeoffs.png",
        "simulation.png",
        "validation.png",
        "timings.json",
    }
    summary = json.loads((output / "summary.json").read_text())
    assert len(summary["cases"]) == 2
    for case in summary["cases"]:
        assert case["max_dual_residual"] <= 2e-11
        refinement = case["refinement"]
        assert [(r["coarse_steps"], r["fine_steps"]) for r in refinement] == [(40, 80), (80, 160)]
        for key in ("max_value_change", "max_initial_quote_change", "max_initial_service_change"):
            assert refinement[1][key] < 0.6 * refinement[0][key]
        for policy in case["policies"].values():
            metrics = policy["forward"]
            assert metrics["service_target"] == 0.2
            assert metrics["objective"] == pytest.approx(
                metrics["pnl"] - metrics["inventory_risk_cost"] - metrics["service_penalty"]
            )
            assert metrics["max_mass_error"] < 1e-9
            assert policy["monte_carlo"]["objective"]["samples"] == 8
        assert case["paired_numerical_minus_baseline"]["objective"]["samples"] == 8
        if case["target"]["strength"] == 0:
            assert case["paired_numerical_minus_baseline"]["objective"]["mean"] == pytest.approx(
                0, abs=1e-10
            )
    with np.load(output / "controls.npz", allow_pickle=False) as archive:
        assert archive["case_0_initial_numerical_dual"].shape == (5,)
    stable = {p.name: p.read_bytes() for p in output.iterdir() if p.name != "timings.json"}
    repeated = run_command(config, study, output)
    assert repeated.returncode == 0, repeated.stderr
    assert stable == {p.name: p.read_bytes() for p in output.iterdir() if p.name != "timings.json"}


@pytest.mark.parametrize("invalid", ["paths", "target", "terminal", "steps", "duplicate"])
def test_invalid_study_preserves_prior_exports(tmp_path, invalid):
    config, study = inputs(tmp_path)
    scenario = json.loads(config.read_text())
    settings = json.loads(study.read_text())
    if invalid == "paths":
        settings["paths"] = 1
    elif invalid == "target":
        settings["target_levels"] = [1]
    elif invalid == "terminal":
        scenario["dealer"]["terminal_cost_per_unit"] = 0.1
    elif invalid == "steps":
        settings["time_steps"] = 1
    else:
        settings["target_levels"] = [0.2, 0.2]
    config.write_text(json.dumps(scenario))
    study.write_text(json.dumps(settings))
    output = tmp_path / "output"
    output.mkdir()
    (output / "previous.txt").write_text("original")
    result = run_command(config, study, output)
    assert result.returncode == 2 and "Traceback" not in result.stderr
    assert {p.name: p.read_text() for p in output.iterdir()} == {"previous.txt": "original"}


def test_empty_realized_ratio_samples_remain_undefined(tmp_path):
    config, study = inputs(tmp_path)
    scenario = json.loads(config.read_text())
    scenario["market"]["sizes"][0]["rate_per_side"] = 0.00001
    config.write_text(json.dumps(scenario))
    settings = json.loads(study.read_text())
    settings["strengths"] = [5]
    study.write_text(json.dumps(settings))
    output = tmp_path / "output"
    result = run_command(config, study, output)
    assert result.returncode == 0, result.stderr
    summary = json.loads((output / "summary.json").read_text())
    for policy in summary["cases"][0]["policies"].values():
        ratio = policy["monte_carlo"]["size_weighted_hit_ratio"]
        assert ratio["samples"] == 0 and ratio["mean"] is None
        assert policy["undefined_realized_ratios"] == 8


def test_quote_plot_uses_smallest_size_when_larger_bucket_is_configured_first():
    market = MarketConfig((SizeBucket(5, 0), SizeBucket(1, 2)), (Flow("standard", 1),))
    config = ControlConfig(2, time_steps=40)
    target = HitRatioTarget(0.2, 0)
    solutions = dict(
        risk_only=solve_inventory(market, config),
        target_numerical=solve_service_control(market, config, target),
        target_quadratic=solve_service_quadratic(market, config, target),
    )
    figure = _comparison(
        solutions, target, dict(cash="currency", price="currency/unit", quantity="units")
    )
    assert len(figure.axes[0].lines) == 2
    assert all("risk only" not in line.get_label() for line in figure.axes[0].lines)
    assert all(np.any(np.isfinite(line.get_ydata())) for line in figure.axes[1].lines)
