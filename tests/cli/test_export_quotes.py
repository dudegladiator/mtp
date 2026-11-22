import csv
import json
import subprocess
import sys

import pytest


def run_export(directory, *arguments):
    return subprocess.run(
        [sys.executable, "-m", "mtp.cli.export_quotes", "--output-dir", str(directory), *arguments],
        capture_output=True,
        text=True,
        timeout=30,
    )


def test_export_matches_the_worked_example_and_is_repeatable(tmp_path):
    arguments = ("--alpha", "-2", "--beta", "1", "--reference-price", "100")
    result = run_export(tmp_path, *arguments)

    assert result.returncode == 0, result.stderr
    summary = json.loads((tmp_path / "quote-summary.json").read_text())
    assert summary["optimal_offset"] == pytest.approx(2.0)
    assert summary["optimal_fill_probability"] == pytest.approx(0.5)
    assert summary["optimal_expected_revenue"] == pytest.approx(1.0)
    assert summary["dealer_bid"] == pytest.approx(98.0)
    assert summary["dealer_ask"] == pytest.approx(102.0)

    with (tmp_path / "pricing-curves.csv").open() as stream:
        rows = list(csv.DictReader(stream))
    assert float(rows[0]["offset"]) == 0
    assert float(rows[0]["expected_revenue"]) == 0
    best = max(rows, key=lambda row: float(row["expected_revenue"]))
    assert float(best["offset"]) == pytest.approx(2.0)
    assert float(best["fill_probability"]) == pytest.approx(0.5)
    assert float(best["expected_revenue"]) == pytest.approx(1.0)
    assert (tmp_path / "pricing-curves.png").read_bytes().startswith(b"\x89PNG\r\n\x1a\n")

    first_run = {path.name: path.read_bytes() for path in tmp_path.iterdir()}
    repeated = run_export(tmp_path, *arguments)
    assert repeated.returncode == 0, repeated.stderr
    assert {path.name: path.read_bytes() for path in tmp_path.iterdir()} == first_run


@pytest.mark.parametrize(
    "arguments, message",
    [(("--beta", "0"), "beta"), (("--reference-price", "nan"), "reference price")],
)
def test_export_rejects_invalid_parameters_without_creating_results(tmp_path, arguments, message):
    output = tmp_path / "invalid"
    result = run_export(output, *arguments)

    assert result.returncode != 0
    assert message in result.stderr
    assert not output.exists()


@pytest.mark.parametrize(
    "arguments, message",
    [
        (
            ("--alpha", "-2", "--beta", "2e-307", "--reference-price", "1.7e308"),
            "quoted prices",
        ),
        (("--alpha", "-2", "--beta", "2e-308"), "plot range"),
    ],
)
def test_export_rejects_unrepresentable_results_before_overwriting_files(
    tmp_path, arguments, message
):
    summary = tmp_path / "quote-summary.json"
    summary.write_text('{"previous": "export"}\n')
    previous = {path.name: path.read_bytes() for path in tmp_path.iterdir()}

    result = run_export(tmp_path, *arguments)

    assert result.returncode == 2, result.stderr
    assert message in result.stderr
    assert "Traceback" not in result.stderr
    assert "RuntimeWarning" not in result.stderr
    assert {path.name: path.read_bytes() for path in tmp_path.iterdir()} == previous
