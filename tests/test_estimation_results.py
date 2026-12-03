import csv
import json
from pathlib import Path

import pytest

from mtp.estimation_robustness import break_even_crossings

ROOT = Path("results/estimation-robustness")


def test_saved_estimation_robustness_pack_reconciles_sweep_and_crossings():
    study = json.loads((ROOT / "study.json").read_text())
    summary = json.loads((ROOT / "summary.json").read_text())
    with (ROOT / "sweep.csv").open(newline="") as stream:
        rows = list(csv.DictReader(stream))

    estimates = [float(row["estimated_high_cost"]) for row in rows]
    assert estimates == study["estimated_high_costs"]
    assert len(summary["cases"]) == len(rows) == 6
    assert all(row["status"] == "matched" for row in rows)
    assert max(float(row["pair_service_error"]) for row in rows) <= 2 * study["tolerance"]

    points = [
        (float(row["estimated_high_cost"]), float(row["economic_difference"])) for row in rows
    ]
    assert summary["break_even_crossings"] == break_even_crossings(points)
    assert summary["actual_high_cost"] == 0.8
    correct = rows[estimates.index(summary["actual_high_cost"])]
    assert float(correct["economic_difference"]) == pytest.approx(0.4873759915510194)
    assert float(correct["quality_high_flow_service"]) < float(correct["raw_high_flow_service"])
    assert (ROOT / "estimation-robustness.png").read_bytes().startswith(b"\x89PNG")
