import hashlib
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

from mtp.cli.compare_two_asset import (
    _comparison_figure,
    _correlation_figure,
    _load,
    _surface_figure,
)
from mtp.events import Flow, MarketConfig, SizeBucket
from mtp.two_asset import TwoAssetConfig, TwoAssetMarket
from mtp.two_asset_comparison import quote_slices
from mtp.two_asset_control import solve_two_asset
from mtp.two_asset_quadratic import solve_two_asset_quadratic


def inputs(tmp_path):
    config = json.loads(Path("configs/two-bond-comparison.json").read_text())
    config["control"].update(inventory_limits=[2, 2], time_steps=10)
    config["refinement_steps"] = [20, 40]
    config["timing_repeats"] = 1
    path = tmp_path / "config.json"
    path.write_text(json.dumps(config))
    return path


def test_surfaces_show_actual_quotes_and_mask_inventory_blocked_bids():
    asset = MarketConfig((SizeBucket(1, 2),), (Flow("standard", 1),))
    market = TwoAssetMarket((asset, asset), 0.5)
    config = TwoAssetConfig((1, 1), time_steps=10)
    reference = solve_two_asset(market, config)
    quadratic = solve_two_asset_quadratic(market, config)
    figure = _surface_figure(
        reference, quadratic, dict(cash="currency", price="currency/unit", quantity="units")
    )
    panel = next(axis for axis in figure.axes if axis.get_title() == "Quadratic bond 1 bid")
    quotes = panel.collections[0].get_array()
    assert np.all(np.ma.getmaskarray(quotes)[:, -1])
    assert quotes[1, 1] == pytest.approx(quadratic.quote(0, (0, 0), 0, "bid", 1, "standard"))
    for first, second in ((0, 1), (2, 3)):
        assert (
            figure.axes[first].collections[0].get_clim()
            == figure.axes[second].collections[0].get_clim()
        )


def test_source_configuration_and_graphical_markers_preserve_published_units():
    _, market, config, metadata, markers = _load(Path("configs/begv-two-bond.json"))
    np.testing.assert_allclose(market.covariance, [[1.44, 0.36], [0.36, 0.36]])
    assert market.horizon == 7
    assert [a.drift for a in market.assets] == [0.1, -0.1]
    assert config.risk_aversion == 8e-6
    assert config.inventory_limits == (75000, 300000)
    assert config.inventory_steps == (6250, 6250)
    assert config.time_steps == 100
    for asset in market.assets:
        assert sum(b.rate_per_side for b in asset.sizes) == pytest.approx(30)
        assert [b.size for b in asset.sizes] == [6250, 12500, 18750, 25000]
        np.testing.assert_allclose(
            [b.rate_per_side / 30 for b in asset.sizes], [0.534, 0.350, 0.097, 0.019]
        )
    assert len(markers) == 24
    assert {int(m["figure"]) for m in markers} == {8, 9, 10, 11}
    assert len(metadata["sha256"]) == 64


def test_source_comparison_exports_calculated_errors_and_rejects_changed_pdf(tmp_path):
    path = inputs(tmp_path)
    config = json.loads(path.read_text())
    config["correlations"] = [0]
    config["control"]["risk_aversion"] = 0
    for asset in config["market"]["assets"]:
        for bucket in asset["sizes"]:
            bucket.update(rate_per_side=0, fill_model=dict(alpha=-2, beta=1))
    pdf = tmp_path / "paper.pdf"
    pdf.write_bytes(b"source checksum fixture")
    markers = tmp_path / "markers.csv"
    markers.write_text(
        "figure,asset,inventory_axis,inventory_1,inventory_2,size,policy,reference_offset,uncertainty\n"
        "8,0,0,0,0,1,numerical_reference,2,0.000001\n"
        "8,0,0,0,0,1,quadratic_approximation,2,0.000001\n"
    )
    metadata = dict(
        configuration={k: config[k] for k in ("market", "control")},
        source_pdf="paper.pdf",
        sha256=hashlib.sha256(pdf.read_bytes()).hexdigest(),
        markers="markers.csv",
        markers_sha256=hashlib.sha256(markers.read_bytes()).hexdigest(),
    )
    (tmp_path / "extraction.json").write_text(json.dumps(metadata))
    config["source"] = "extraction.json"
    path.write_text(json.dumps(config))
    output = tmp_path / "output"
    result = run_command(path, output)
    assert result.returncode == 0, result.stderr
    summary = json.loads((output / "summary.json").read_text())
    assert summary["source_comparison"] == dict(
        points=2, max_absolute_error=0.0, within_graphical_uncertainty=2
    )
    previous = {p.name: p.read_bytes() for p in output.iterdir()}
    pdf.write_bytes(b"changed source")
    result = run_command(path, output)
    assert result.returncode == 2 and "checksum" in result.stderr
    assert previous == {p.name: p.read_bytes() for p in output.iterdir()}


def run_command(config, output):
    return subprocess.run(
        [
            sys.executable,
            "-m",
            "mtp.cli.compare_two_asset",
            "--config",
            str(config),
            "--output-dir",
            str(output),
        ],
        capture_output=True,
        text=True,
        timeout=30,
    )


def test_two_asset_command_exports_repeatable_curves_refinement_and_separate_timings(tmp_path):
    config = inputs(tmp_path)
    output = tmp_path / "output"
    result = run_command(config, output)
    assert result.returncode == 0, result.stderr
    assert {p.name for p in output.iterdir()} == {
        "config.json",
        "summary.json",
        "quotes.csv",
        "values.npz",
        "comparison.png",
        "surfaces.png",
        "correlation.png",
        "timings.json",
        "source-comparison.csv",
    }
    summary = json.loads((output / "summary.json").read_text())
    assert len(summary["cases"]) == 3
    for case in summary["cases"]:
        assert case["max_scaled_residual"] <= 1
        assert case["errors"]["max_quote_error"] >= 0
        assert [row["time_steps"] for row in case["refinement"]] == [20, 40]
        if case["correlation"] == 0:
            assert case["max_additivity_error"] < 1e-9
    with np.load(output / "values.npz", allow_pickle=False) as archive:
        assert archive["case_0_reference_values"].shape == (5, 5)
        assert archive["case_0_a"].shape == (11, 2, 2)
    timing = json.loads((output / "timings.json").read_text())
    assert timing["source_sha256"] == summary["source_sha256"]
    assert timing["repeats"] == 1
    stable = {p.name: p.read_bytes() for p in output.iterdir() if p.name != "timings.json"}
    repeated = run_command(config, output)
    assert repeated.returncode == 0, repeated.stderr
    assert stable == {p.name: p.read_bytes() for p in output.iterdir() if p.name != "timings.json"}


def test_large_requests_export_when_zero_inventory_quotes_are_blocked(tmp_path):
    path = inputs(tmp_path)
    config = json.loads(path.read_text())
    config["correlations"] = [0]
    for asset in config["market"]["assets"]:
        bucket = asset["sizes"][0]
        bucket["size"] = 3
        asset["sizes"] = [bucket]
    path.write_text(json.dumps(config))
    output = tmp_path / "output"
    result = run_command(path, output)
    assert result.returncode == 0, result.stderr
    assert (output / "comparison.png").stat().st_size > 0
    assert (output / "correlation.png").stat().st_size > 0
    summary = json.loads((output / "summary.json").read_text())
    assert summary["cases"][0]["errors"]["max_quote_error"] is not None


def test_blocked_slice_panels_are_labelled_without_invented_quotes():
    asset = MarketConfig((SizeBucket(3, 2),), (Flow("standard", 1),))
    market = TwoAssetMarket((asset, asset))
    config = TwoAssetConfig((2, 2), time_steps=10)
    reference = solve_two_asset(market, config)
    quadratic = solve_two_asset_quadratic(market, config)
    rows = quote_slices(reference, quadratic)
    units = dict(quantity="units", price="currency/unit")
    comparison = _comparison_figure(rows, [], units)
    correlation = _correlation_figure([dict(correlation=0)], [rows], units)
    assert comparison.axes[0].lines and comparison.axes[3].lines
    for panel in (comparison.axes[1], comparison.axes[2], *correlation.axes):
        assert not panel.lines
        assert any("No admissible bid" in text.get_text() for text in panel.texts)


@pytest.mark.parametrize("invalid", ["correlation", "refinement", "size", "source"])
def test_invalid_comparison_preserves_existing_results(tmp_path, invalid):
    path = inputs(tmp_path)
    config = json.loads(path.read_text())
    if invalid == "correlation":
        config["correlations"] = [1.1]
    elif invalid == "refinement":
        config["refinement_steps"] = [9]
    elif invalid == "size":
        config["market"]["assets"][1]["sizes"][0]["size"] = 0.5
    else:
        config["source"] = "missing-extraction.json"
    path.write_text(json.dumps(config))
    output = tmp_path / "output"
    output.mkdir()
    (output / "previous.txt").write_text("original")
    result = run_command(path, output)
    assert result.returncode == 2 and "Traceback" not in result.stderr
    assert {p.name: p.read_text() for p in output.iterdir()} == {"previous.txt": "original"}
