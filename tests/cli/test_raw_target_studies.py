import csv
import json
import subprocess
import sys
from pathlib import Path

import pytest


def run(module, config, study, output, *extra):
    return subprocess.run(
        [
            sys.executable,
            "-m",
            "mtp.cli." + module,
            "--config",
            str(config),
            "--study",
            str(study),
            "--output-dir",
            str(output),
            *extra,
        ],
        capture_output=True,
        text=True,
        timeout=60,
    )


def inputs(tmp_path):
    scenario = json.loads(Path("configs/hit-ratio-scenario.json").read_text())
    scenario["market"]["sizes"] = scenario["market"]["sizes"][:1]
    scenario["market"]["sizes"][0]["rate_per_side"] = 2
    scenario["dealer"]["inventory_limit"] = 2
    config = tmp_path / "config.json"
    config.write_text(json.dumps(scenario))
    study = tmp_path / "study.json"
    return config, study


def test_flow_study_exports_information_controls_and_is_repeatable(tmp_path):
    config, study = inputs(tmp_path)
    study.write_text(
        json.dumps(
            dict(
                risk_aversion=0.03,
                inventory_step=1,
                time_steps=20,
                paths=4,
                target=0.2,
                strengths=[0, 5],
                cost_gaps=[0, 0.8],
            )
        )
    )
    scenario = json.loads(config.read_text())
    scenario["market"]["flows"] = [
        dict(name=name, probability=0.5, cost_per_unit=0) for name in ["low", "high"]
    ]
    config.write_text(json.dumps(scenario))
    output = tmp_path / "flows"
    result = run("compare_flow_costs", config, study, output)
    assert result.returncode == 0, result.stderr
    summary = json.loads((output / "summary.json").read_text())
    assert len(summary["cases"]) == 4
    for case in summary["cases"]:
        assert set(case["policies"]) == {"risk_only", "raw_unaware", "raw_informed"}
        if case["cost_gap"] == 0:
            assert case["paired_informed_minus_unaware"]["objective"]["mean"] == 0
    original = {p.name: p.read_bytes() for p in output.iterdir() if p.name != "timings.json"}
    result = run("compare_flow_costs", config, study, output)
    assert result.returncode == 0, result.stderr
    assert original == {
        p.name: p.read_bytes() for p in output.iterdir() if p.name != "timings.json"
    }
    settings = json.loads(study.read_text())
    settings["cost_gaps"] = [-0.1]
    study.write_text(json.dumps(settings))
    result = run("compare_flow_costs", config, study, output)
    assert result.returncode == 2 and "Traceback" not in result.stderr
    assert original == {
        p.name: p.read_bytes() for p in output.iterdir() if p.name != "timings.json"
    }


@pytest.mark.parametrize("step,limit,inventory", [(1, 3, -2), (0.1, 0.3, -0.2)])
def test_reconstruction_exports_convergence_and_checks_source_before_writes(
    tmp_path, step, limit, inventory
):
    config, study = inputs(tmp_path)
    scenario = json.loads(config.read_text())
    smallest = scenario["market"]["sizes"][0]
    smallest["size"] = step
    scenario["market"]["sizes"] = [{**smallest, "size": 2 * step}, smallest]
    scenario["dealer"]["inventory_limit"] = limit
    config.write_text(json.dumps(scenario))
    study.write_text(
        json.dumps(
            dict(
                risk_aversion=1,
                inventory_step=step,
                time_steps=40,
                horizons=[0.25, 0.5, 1],
                target=0.1,
                strengths=[0, 10],
                diagnostic_strength=10,
                volatilities=[0.5, 1, 2],
                quote_tolerance=0.001,
            )
        )
    )
    output = tmp_path / "source"
    result = run("reconstruct_raw_target", config, study, output)
    assert result.returncode == 0, result.stderr
    summary = json.loads((output / "summary.json").read_text())
    with (output / "quotes.csv").open(newline="") as stream:
        quotes = list(csv.DictReader(stream))
    boundary = next(
        row
        for row in quotes
        if row["policy"] == "numerical" and float(row["inventory"]) == inventory
    )
    # The smallest ask exactly reaches the limit; twice that size is blocked.
    assert boundary["ask"] != ""
    opposite = next(
        row
        for row in quotes
        if row["policy"] == "numerical" and float(row["inventory"]) == -inventory
    )
    assert opposite["bid"] != ""
    assert summary["quote_size"] == step
    assert summary["reproduction_status"] == "conditional reconstruction"
    assert len(summary["cases"]) == 2
    assert all(len(case["horizon_checks"]) == 2 for case in summary["cases"])
    assert summary["source_comparison_status"] == "configuration differs from published inputs"
    assert len(summary["volatility_sensitivity"]) == 3
    stable = {p.name: p.read_bytes() for p in output.iterdir() if p.name != "timings.json"}
    result = run("reconstruct_raw_target", config, study, output)
    assert result.returncode == 0, result.stderr
    assert stable == {p.name: p.read_bytes() for p in output.iterdir() if p.name != "timings.json"}
    source = tmp_path / "source-data"
    source.mkdir()
    manifest = json.loads(Path("data/bc-2026/extraction.json").read_text())
    manifest["source_pdf"] = str(Path(manifest["source_pdf"]).name)
    (source / "extraction.json").write_text(json.dumps(manifest))
    (source / manifest["source_pdf"]).write_bytes(b"altered source")
    (source / "markers.csv").write_bytes(Path("data/bc-2026/markers.csv").read_bytes())
    result = run("reconstruct_raw_target", config, study, output, "--source-data", str(source))
    assert result.returncode == 2 and "checksum" in result.stderr
    assert stable == {p.name: p.read_bytes() for p in output.iterdir() if p.name != "timings.json"}
