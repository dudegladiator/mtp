import json
import math
from pathlib import Path

import pytest

from mtp.demo import run_demo


def small_config(tmp_path):
    config = json.loads(Path("configs/quality-scenario.json").read_text())
    config["market"]["sizes"] = config["market"]["sizes"][:1]
    config["market"]["sizes"][0]["rate_per_side"] = 2
    config["dealer"]["inventory_limit"] = 2
    path = tmp_path / "demo.json"
    path.write_text(json.dumps(config))
    return path


def assert_rows_close(left, right):
    assert len(left) == len(right)
    for a, b in zip(left, right, strict=True):
        assert a.keys() == b.keys()
        for key, value in a.items():
            if isinstance(value, (int, float)):
                assert value == pytest.approx(b[key], abs=1e-9)
            else:
                assert value == b[key]


def test_demo_is_deterministic_and_reconciles_one_shared_tape(tmp_path):
    path = small_config(tmp_path)
    result = run_demo(str(path), seed=10)
    assert result == run_demo(path, seed=10)
    assert set(result) == {
        "config",
        "parameters",
        "tape",
        "ledgers",
        "summaries",
        "quotes",
        "targets",
        "source_sha256",
    }
    assert result["config"]["seed"] == result["parameters"]["seed"] == 10
    assert len(result["source_sha256"]) == 64
    assert set(result["ledgers"]) == {"risk_only", "raw_target", "quality_target"}
    tape_keys = result["tape"][0].keys()
    for name, ledger in result["ledgers"].items():
        assert [{key: row[key] for key in tape_keys} for row in ledger] == result["tape"]
        initial = ledger[0]["marked_wealth"]
        for row in ledger:
            assert abs(row["inventory"]) <= 2
            assert row["marked_wealth"] == pytest.approx(
                row["cash"] + row["inventory"] * row["reference_price"]
            )
            assert row["pnl"] == pytest.approx(row["marked_wealth"] - initial, abs=1e-9)
            assert row["pnl"] == pytest.approx(
                row["spread_revenue"] - row["flow_cost"] + row["price_pnl"] - row["terminal_cost"],
                abs=1e-9,
            )
        summary = result["summaries"][name]
        assert summary["pnl"] == ledger[-1]["pnl"]
        assert summary["requested_volume"] == sum(
            row["size"] for row in result["tape"] if row["kind"] == "rfq"
        )
        assert summary["service_strength"] == summary["service_penalty"] == 0
        assert summary["service_weights"] == pytest.approx(dict(low=1, high=math.exp(-2.4)))
        assert summary["objective"] == pytest.approx(
            summary["pnl"] - summary["inventory_risk_cost"]
        )
        assert summary["flow_cost"] == pytest.approx(
            0.8 * summary["by_flow"]["high"]["filled_volume"]
        )
    assert result["targets"]["risk_only"] is None
    assert result["targets"]["raw_target"] == dict(level=0.2, strength=8)
    assert result["targets"]["quality_target"]["strength"] == 8


@pytest.mark.parametrize("strength,sensitivity", [(0, 3), (8, 0)])
def test_demo_reduction_controls_preserve_quotes_and_trades(tmp_path, strength, sensitivity):
    result = run_demo(small_config(tmp_path), seed=10, strength=strength, sensitivity=sensitivity)
    baseline = "risk_only" if strength == 0 else "raw_target"
    assert_rows_close(result["quotes"]["quality_target"], result["quotes"][baseline])
    assert_rows_close(result["ledgers"]["quality_target"], result["ledgers"][baseline])
    if strength == 0:
        assert_rows_close(result["ledgers"]["raw_target"], result["ledgers"]["risk_only"])


def test_demo_controls_change_model_outputs_without_changing_shared_requests(tmp_path):
    path = small_config(tmp_path)
    baseline = run_demo(path, seed=10)
    changed = run_demo(path, seed=10, risk_aversion=0.3, target=0.4)
    assert baseline["tape"] == changed["tape"]
    assert baseline["quotes"]["risk_only"] != changed["quotes"]["risk_only"]
    assert baseline["quotes"]["raw_target"] != changed["quotes"]["raw_target"]
    assert baseline["tape"] != run_demo(path, seed=11)["tape"]


@pytest.mark.parametrize(
    "parameters",
    [
        dict(seed=-1),
        dict(seed=True),
        dict(seed=None),
        dict(risk_aversion=-0.1),
        dict(risk_aversion=float("nan")),
        dict(target=0),
        dict(target=1),
        dict(strength=-1),
        dict(sensitivity=float("inf")),
    ],
)
def test_demo_rejects_invalid_controls_before_running(tmp_path, parameters):
    with pytest.raises(ValueError):
        run_demo(small_config(tmp_path), **parameters)


@pytest.mark.parametrize("change", ["inventory", "arrivals", "sizes", "flows"])
def test_demo_rejects_batch_sized_configurations(tmp_path, change):
    path = small_config(tmp_path)
    config = json.loads(path.read_text())
    if change == "inventory":
        config["dealer"]["inventory_limit"] = 21
    elif change == "arrivals":
        config["market"]["sizes"][0]["rate_per_side"] = 100
    elif change == "sizes":
        bucket = config["market"]["sizes"][0]
        config["market"]["sizes"] = [{**bucket, "size": size} for size in (1, 2, 3, 4)]
    else:
        config["market"]["flows"] = [
            dict(name=name, probability=1 / 3, cost_per_unit=0) for name in ("a", "b", "c")
        ]
    path.write_text(json.dumps(config))
    with pytest.raises(ValueError, match="demo"):
        run_demo(path)


def test_default_demo_is_small_and_has_inspectable_fills():
    result = run_demo(Path("configs/demo.json"))
    assert result["config"]["dealer"]["inventory_limit"] == 5
    assert result["parameters"]["time_steps"] == 180
    assert sum(row["kind"] == "rfq" for row in result["tape"]) > 20
    assert sum(s["fills"] for s in result["summaries"].values()) > 0
