"""Read the saved research evidence without running or changing an experiment."""

import json
from pathlib import Path

STUDIES = {
    "static-quotes": dict(
        title="Static quote tradeoff",
        source="Logistic RFQ quote model",
        status="Declared synthetic mechanism",
    ),
    "single-bond": dict(
        title="RFQ simulation and accounting",
        source="Shared RFQ event engine",
        status="Illustrative synthetic replay",
    ),
    "inventory-control": dict(
        title="Inventory-aware quoting",
        source="G2017 control with logistic RFQs",
        status="Declared synthetic control study",
    ),
    "baseline-validation": dict(
        title="Baseline validation and G2017",
        source="G2017 Model B, Figures 8 and 9",
        status="Conditional source reconstruction and synthetic validation",
    ),
    "approximation-comparison": dict(
        title="Single-bond approximation",
        source="BEGV quadratic approximation",
        status="Declared synthetic accuracy and runtime study",
    ),
    "two-bond-comparison": dict(
        title="Two-bond covariance",
        source="BEGV multi-asset control",
        status="Bounded synthetic two-asset benchmark",
    ),
    "begv-two-bond": dict(
        title="BEGV source figures",
        source="BEGV Section 6, Figures 8 to 11",
        status="Selected source-figure comparison with declared numerical settings",
    ),
    "hit-ratio-comparison": dict(
        title="Raw service targeting",
        source="BC2026 raw hit-ratio mechanism",
        status="Declared synthetic policy comparison",
    ),
    "bc-reconstruction": dict(
        title="BC2026 reconstruction",
        source="BC2026 Figures 1 to 5",
        status="Conditional source reconstruction with missing-input assumptions",
    ),
    "flow-cost-comparison": dict(
        title="Flow costs and information",
        source="BC2026 and equally informed controls",
        status="Synthetic information-ablation study",
    ),
    "quality-comparison": dict(
        title="Quality-adjusted targets",
        source="N2026 weighted service mechanism",
        status="Declared synthetic mechanism, not the source's 20-bond tables",
    ),
    "service-frontiers": dict(
        title="Matched service and robustness",
        source="BC2026 and N2026 policy families",
        status="Declared synthetic matched-service comparison",
    ),
    "estimation-robustness": dict(
        title="Estimation robustness frontier",
        source="Additional analysis of BC2026 and N2026 policy families",
        status="Declared synthetic forward sensitivity study",
    ),
}

_ARTIFACT_SUFFIXES = {".md", ".json", ".csv", ".png", ".npz"}


def _folder(root: Path, slug: str) -> Path:
    if slug not in STUDIES:
        raise ValueError("unknown saved research study")
    return Path(root) / "results" / slug


def load_study(root: Path, slug: str) -> dict:
    """Load the committed summary, interpretation and available artifact names."""
    folder = _folder(root, slug)
    summary_name = "quote-summary.json" if slug == "static-quotes" else "summary.json"
    summary = json.loads((folder / summary_name).read_text())
    notes = (folder / "README.md").read_text()
    files = tuple(
        sorted(p.name for p in folder.iterdir() if p.is_file() and p.suffix in _ARTIFACT_SUFFIXES)
    )
    return dict(
        **STUDIES[slug],
        summary=summary,
        notes=notes,
        files=files,
        figures=tuple(name for name in files if name.endswith(".png")),
    )


def artifact_path(root: Path, slug: str, filename: str) -> Path:
    """Keep downloads inside one known result pack."""
    folder = _folder(root, slug)
    path = folder / filename
    if (
        Path(filename).name != filename
        or path.suffix not in _ARTIFACT_SUFFIXES
        or not path.is_file()
    ):
        raise ValueError("unknown saved research artifact")
    return path


def estimation_rows(summary: dict) -> list[dict]:
    """Flatten the saved estimation sweep without recomputing policy results."""
    rows = []
    for case in summary["cases"]:
        row = {
            key: case[key]
            for key in (
                "estimated_high_cost",
                "estimation_error",
                "desired_service",
                "status",
            )
        }
        if case["status"] != "matched":
            row["reason"] = case["reason"]
            rows.append(row)
            continue
        differences = case["forward_quality_minus_raw"]
        row.update(
            pair_error=case["absolute_pair_service_error"],
            pnl_difference=differences["pnl"],
            economic_difference=differences["economic_objective"],
            flow_cost_difference=differences["flow_cost"],
            inventory_exposure_difference=differences["inventory_exposure"],
        )
        for name in ("raw", "quality"):
            forward = case["policies"][name]["forward"]
            row.update(
                {
                    name + "_quality_service": forward["time_average_instantaneous_service"],
                    name + "_raw_service": forward["raw_time_average_instantaneous_service"],
                    name + "_low_flow_service": forward["by_flow"]["low"]["size_weighted_service"],
                    name + "_high_flow_service": forward["by_flow"]["high"][
                        "size_weighted_service"
                    ],
                }
            )
        rows.append(row)
    return rows


def matched_rows(summary: dict) -> list[dict]:
    """Flatten saved frontier outcomes, retaining excluded requests explicitly."""
    rows = []
    for case in summary["cases"]:
        for match in case["matches"]:
            row = dict(
                case=case["name"],
                strength=case["strength"],
                desired_service=match["desired_service"],
                status=match["status"],
            )
            if match["status"] != "matched":
                row["reason"] = match["reason"]
                rows.append(row)
                continue
            interval = match["paired_quality_minus_raw"]["economic_objective"]
            row.update(
                pair_error=match["absolute_pair_service_error"],
                economic_difference=match["forward_quality_minus_raw"]["economic_objective"],
                paired_mean=interval["mean"],
                paired_lower=interval["lower"],
                paired_upper=interval["upper"],
            )
            for name in ("raw", "quality"):
                forward = match["policies"][name]["forward"]
                row.update(
                    {
                        name + "_service": forward["time_average_instantaneous_service"],
                        name + "_pnl": forward["pnl"],
                        name + "_economic": forward["economic_objective"],
                        name + "_physical_service": forward[
                            "raw_time_average_instantaneous_service"
                        ],
                        name + "_flow_cost": forward["flow_cost"],
                        name + "_inventory_exposure": forward["inventory_exposure"],
                    }
                )
                for flow in ("low", "high"):
                    row[name + "_service_" + flow] = forward["by_flow"][flow][
                        "size_weighted_service"
                    ]
            rows.append(row)
    return rows
