import json
import subprocess
import sys
from pathlib import Path

import pytest

from mtp.cli.validate_baseline import _paper_figure


def run_command(output, *args):
    return subprocess.run(
        [
            sys.executable,
            "-m",
            "mtp.cli.validate_baseline",
            "--paths",
            "8",
            "--output-dir",
            str(output),
            *args,
        ],
        capture_output=True,
        text=True,
        timeout=30,
    )


def test_validation_exports_expectations_confidence_intervals_and_paper_comparison(tmp_path):
    scenario = json.loads(Path("configs/inventory-control-scenario.json").read_text())
    scenario["market"]["sizes"] = [scenario["market"]["sizes"][0]]
    scenario["market"]["sizes"][0]["rate_per_side"] = 2
    scenario["dealer"]["inventory_limit"] = 2
    config = tmp_path / "scenario.json"
    config.write_text(json.dumps(scenario))
    output = tmp_path / "results"
    result = run_command(output, "--config", str(config))
    assert result.returncode == 0, result.stderr
    summary = json.loads((output / "summary.json").read_text())
    assert summary["paths"] == 8
    assert summary["seeds"] == list(range(2026, 2034))
    assert len(summary["policies"]) == 3
    for values in summary["policies"].values():
        assert values["forward"]["max_mass_error"] < 1e-10
        assert values["monte_carlo"]["pnl"]["samples"] == 8
        assert values["monte_carlo"]["pnl"]["confidence"] == 0.95
        assert "pnl" in values["forward_refinement_changes"]
        assert "inventory_exposure" in values["forward_refinement_changes"]
    assert summary["gueant_2017"]["markers"] == 16
    assert summary["gueant_2017"]["max_marker_error"] < 4.5e-6
    expected = {
        "config.json",
        "control.json",
        "summary.json",
        "samples.csv",
        "forward.npz",
        "gueant-config.json",
        "gueant-quotes.csv",
        "validation.png",
        "gueant-model-b.png",
    }
    assert {p.name for p in output.iterdir()} == expected
    first = {p.name: p.read_bytes() for p in output.iterdir()}
    second = run_command(output, "--config", str(config))
    assert second.returncode == 0, second.stderr
    assert {p.name: p.read_bytes() for p in output.iterdir()} == first


@pytest.mark.parametrize("value", ["0", "1", "-1"])
def test_invalid_path_count_preserves_existing_exports(tmp_path, value):
    output = tmp_path / "results"
    output.mkdir()
    (output / "previous.txt").write_text("original")
    result = run_command(output, "--paths", value)
    assert result.returncode == 2
    assert "Traceback" not in result.stderr
    assert {p.name: p.read_text() for p in output.iterdir()} == {"previous.txt": "original"}


@pytest.mark.parametrize("lots,side", [(-6, "bid"), (5, "ask"), (0, "invalid")])
def test_invalid_reference_markers_are_rejected_without_wrapping_indices_or_writing_files(
    tmp_path, lots, side
):
    reference = tmp_path / "reference"
    reference.mkdir()
    (reference / "model-b-markers.csv").write_text(
        f"inventory_lots,side,offset,uncertainty\n{lots},{side},0,0.00001\n"
    )
    (reference / "extraction.json").write_text("{}")
    output = tmp_path / "results"
    output.mkdir()
    (output / "previous.txt").write_text("original")
    result = run_command(output, "--reference-data", str(reference))
    assert result.returncode == 2, result.stderr
    assert "reference marker" in result.stderr
    assert "Traceback" not in result.stderr
    assert {p.name: p.read_text() for p in output.iterdir()} == {"previous.txt": "original"}


def test_paper_plot_displays_the_configured_terminal_cost():
    rows = [
        dict(side=side, inventory_lots=0, reference_offset=0, calculated_offset=0, uncertainty=0)
        for side in ("bid", "ask")
    ]
    figure = _paper_figure(rows, terminal_cost_per_unit=0.01)
    assert "0.01" in figure._suptitle.get_text()
