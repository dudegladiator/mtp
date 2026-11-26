"""Independent accounting and interval checks for the committed research evidence."""

import csv
import json
import math
import statistics
from collections import defaultdict
from pathlib import Path

import pytest
from scipy.stats import t


def test_saved_frontier_pack_reconciles_final_pairs_and_actual_costs():
    root = Path("results/service-frontiers")
    summary = json.loads((root / "summary.json").read_text())
    study = json.loads((root / "study.json").read_text())
    assert json.loads((root / "timings.json").read_text())["cases"]
    for filename in ("frontiers.png", "matched-outcomes.png", "robustness.png", "accuracy.png"):
        assert (root / filename).read_bytes().startswith(b"\x89PNG\r\n\x1a\n")
    with (root / "samples.csv").open(newline="") as stream:
        samples = list(csv.DictReader(stream))
    grouped = defaultdict(dict)
    for row in samples:
        key = (row["case"], float(row["strength"]), float(row["desired_service"]), row["stage"])
        pair = (row["policy"], int(row["seed"]))
        assert pair not in grouped[key]
        grouped[key][pair] = row
    checked = 0
    for case in summary["cases"]:
        costs = {flow["name"]: flow["cost_per_unit"] for flow in case["actual_market"]["flows"]}
        risk = study["risk_aversion"] * case["actual_market"]["volatility"] ** 2 / 2
        for match in case["matches"]:
            if match["status"] != "matched":
                continue
            key = (case["name"], case["strength"], match["desired_service"])
            assert set(match["pilot_seeds"]).isdisjoint(match["validation_seeds"])
            for stage, seeds in (
                ("pilot", match["pilot_seeds"]),
                ("validation", match["validation_seeds"]),
            ):
                rows = grouped[key + (stage,)]
                assert set(rows) == {
                    (policy, seed) for policy in ("raw", "quality") for seed in seeds
                }
                for row in rows.values():
                    checked += 1
                    expected_cost = sum(
                        cost * float(row[f"flow_{flow}_filled_volume"])
                        for flow, cost in costs.items()
                    )
                    assert float(row["flow_cost"]) == pytest.approx(expected_cost)
                    assert float(row["pnl"]) == pytest.approx(
                        float(row["spread_revenue"])
                        - expected_cost
                        + float(row["price_pnl"])
                        - float(row["terminal_cost"]),
                        abs=1e-9,
                    )
                    assert float(row["economic_objective"]) == pytest.approx(
                        float(row["pnl"]) - risk * float(row["inventory_exposure"]), abs=1e-9
                    )
            final = grouped[key + ("validation",)]
            seeds = match["validation_seeds"]
            assert len(seeds) == match["budget"]["paths"]
            for metric in ("pnl", "economic_objective"):
                differences = [
                    float(final["quality", seed][metric]) - float(final["raw", seed][metric])
                    for seed in seeds
                ]
                mean = statistics.mean(differences)
                se = statistics.stdev(differences) / math.sqrt(len(differences))
                half_width = t.ppf(0.975, len(differences) - 1) * se
                saved = match["paired_quality_minus_raw"][metric]
                assert saved["samples"] == len(seeds)
                assert saved["mean"] == pytest.approx(mean, abs=1e-9)
                assert saved["standard_error"] == pytest.approx(se, abs=1e-9)
                assert saved["lower"] == pytest.approx(mean - half_width, abs=1e-9)
                assert saved["upper"] == pytest.approx(mean + half_width, abs=1e-9)
    assert checked == len(samples) > 0
