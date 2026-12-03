import json
from pathlib import Path

import pytest

from mtp.research_results import (
    STUDIES,
    artifact_path,
    estimation_rows,
    load_study,
    matched_rows,
)


def test_catalog_loads_the_thirteen_saved_studies_without_recomputing_them():
    assert len(STUDIES) == 13
    for slug in STUDIES:
        study = load_study(Path("."), slug)
        assert study["title"] and study["source"] and study["status"]
        assert study["summary"] and study["notes"]
        assert study["figures"]
        for filename in study["figures"]:
            assert artifact_path(Path("."), slug, filename).read_bytes().startswith(b"\x89PNG")
    static = load_study(Path("."), "static-quotes")
    assert static["summary"] == json.loads(
        Path("results/static-quotes/quote-summary.json").read_text()
    )


def test_matched_rows_keep_the_saved_economics_service_and_flow_tradeoffs():
    summary = load_study(Path("."), "service-frontiers")["summary"]
    rows = matched_rows(summary)
    assert len(rows) == 12
    row = next(
        r
        for r in rows
        if r["case"] == "baseline" and r["strength"] == 20 and r["desired_service"] == 0.15
    )
    assert row["status"] == "matched"
    assert row["raw_service"] == pytest.approx(0.14997936928556685)
    assert row["quality_service"] == pytest.approx(0.15000086762091652)
    assert row["raw_pnl"] == pytest.approx(0.8293501077863663)
    assert row["quality_pnl"] == pytest.approx(1.2624809709594114)
    assert row["paired_lower"] == pytest.approx(0.056637432391853204)
    assert row["paired_upper"] == pytest.approx(0.9255207062931665)
    assert row["quality_physical_service"] < row["raw_physical_service"]
    assert row["quality_service_high"] < row["raw_service_high"]
    assert row["quality_flow_cost"] < row["raw_flow_cost"]
    assert row["quality_inventory_exposure"] < row["raw_inventory_exposure"]


def test_estimation_rows_expose_the_break_even_tradeoff_without_recomputing_it():
    study = load_study(Path("."), "estimation-robustness")
    rows = estimation_rows(study["summary"])

    assert len(rows) == 6
    correct = next(row for row in rows if row["estimated_high_cost"] == 0.8)
    assert correct["economic_difference"] == pytest.approx(0.4873759915510194)
    assert correct["quality_high_flow_service"] < correct["raw_high_flow_service"]
    adverse = next(row for row in rows if row["estimated_high_cost"] == 1.6)
    assert adverse["economic_difference"] == pytest.approx(-0.15691001168539642)
    crossing = study["summary"]["break_even_crossings"][1]
    assert crossing["bracket"] == [1.2, 1.6]
    assert crossing["interpolated_estimate"] == pytest.approx(1.2868011202964875)


def test_excluded_points_are_retained_without_fabricated_matches():
    summary = dict(
        cases=[
            dict(
                name="fixture",
                strength=8,
                matches=[
                    dict(status="outside_overlap", desired_service=0.99, reason="No extrapolation")
                ],
            )
        ]
    )
    assert matched_rows(summary) == [
        dict(
            case="fixture",
            strength=8,
            desired_service=0.99,
            status="outside_overlap",
            reason="No extrapolation",
        )
    ]


@pytest.mark.parametrize(
    "slug,filename",
    [
        ("../", "README.md"),
        ("service-frontiers", "../../README.md"),
        ("service-frontiers", "summary.json/../config.json"),
        ("service-frontiers", "/etc/passwd"),
        ("service-frontiers", "missing.csv"),
    ],
)
def test_artifact_downloads_are_limited_to_known_saved_files(slug, filename):
    with pytest.raises(ValueError):
        artifact_path(Path("."), slug, filename)


def test_missing_evidence_is_not_replaced_with_synthetic_defaults(tmp_path):
    with pytest.raises(FileNotFoundError):
        load_study(tmp_path, "service-frontiers")
