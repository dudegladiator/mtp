"""Compare bounded two-bond control and the covariance-aware quadratic approximation."""

import argparse
import csv
import hashlib
import io
import json
import platform
import time
from dataclasses import asdict, replace
from pathlib import Path

import matplotlib
import numpy as np
import scipy
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure

from mtp.accounting import project_inventory
from mtp.events import Flow, MarketConfig, SizeBucket
from mtp.quotes import LogisticQuoteModel
from mtp.reporting import csv_text, json_text, source_hash
from mtp.two_asset import TwoAssetConfig, TwoAssetMarket
from mtp.two_asset_comparison import compare_two_asset, quote_slices, reference_refinement
from mtp.two_asset_control import solve_two_asset
from mtp.two_asset_quadratic import solve_two_asset_quadratic

_NEWTON = dict(rtol=1e-10, atol=1e-8, max_iterations=30)


def _load(path):
    data = json.loads(path.read_text())
    if set(data) != {
        "scenario",
        "scope",
        "units",
        "market",
        "control",
        "correlations",
        "refinement_steps",
        "timing_repeats",
        "source",
    }:
        raise ValueError("unexpected or missing comparison configuration fields")
    if set(data["units"]) != {"cash", "price", "quantity", "time"}:
        raise ValueError("declare cash, price, quantity, and time units")
    assets = []
    for specification in data["market"]["assets"]:
        specification = specification.copy()
        specification["sizes"] = tuple(
            SizeBucket(**(bucket | {"fill_model": LogisticQuoteModel(**bucket["fill_model"])}))
            for bucket in specification["sizes"]
        )
        specification["flows"] = tuple(Flow(**flow) for flow in specification["flows"])
        assets.append(MarketConfig(**specification))
    market = TwoAssetMarket(tuple(assets), data["market"]["correlation"])
    config = TwoAssetConfig(**data["control"])
    correlations = data["correlations"]
    if not correlations or len(correlations) != len(set(correlations)):
        raise ValueError("correlations must be nonempty and unique")
    for correlation in correlations:
        replace(market, correlation=correlation)
    steps = config.time_steps
    if not data["refinement_steps"]:
        raise ValueError("declare reference refinement steps")
    for fine in data["refinement_steps"]:
        if type(fine) is not int or fine <= steps or fine % steps:
            raise ValueError("refinement steps must increase and divide into the next grid")
        steps = fine
    if type(data["timing_repeats"]) is not int or data["timing_repeats"] < 1:
        raise ValueError("timing_repeats must be a positive integer")
    for asset, limit in zip(market.assets, config.inventory_limits):
        if min(b.size for b in asset.sizes) > 2 * limit:
            raise ValueError("each asset needs an admissible request size")
    metadata = None
    markers = []
    if data["source"] is not None:
        location = path.parent / data["source"]
        metadata = json.loads(location.read_text())
        if metadata["configuration"] != {
            "market": data["market"],
            "control": data["control"],
        } or correlations != [market.correlation]:
            raise ValueError("source comparison configuration differs from the pinned extraction")
        pdf = location.parent / metadata["source_pdf"]
        if hashlib.sha256(pdf.read_bytes()).hexdigest() != metadata["sha256"]:
            raise ValueError("source PDF checksum differs from the extraction")
        csv_path = location.parent / metadata["markers"]
        if hashlib.sha256(csv_path.read_bytes()).hexdigest() != metadata["markers_sha256"]:
            raise ValueError("source marker checksum differs from the extraction")
        markers = list(csv.DictReader(io.StringIO(csv_path.read_text())))
    return data, market, config, metadata, markers


def _source_rows(markers, reference, quadratic):
    rows = []
    for marker in markers:
        q = [float(marker["inventory_1"]), float(marker["inventory_2"])]
        solution = reference if marker["policy"] == "numerical_reference" else quadratic
        actual = solution.quote(
            0, q, int(marker["asset"]), "bid", float(marker["size"]), "standard"
        )
        expected, uncertainty = float(marker["reference_offset"]), float(marker["uncertainty"])
        rows.append(
            dict(
                marker,
                calculated_offset=actual,
                error=actual - expected,
                within_graphical_uncertainty=abs(actual - expected) <= uncertainty,
            )
        )
    return rows


def _comparison_figure(rows, source, units):
    figure = Figure(figsize=(12, 8))
    FigureCanvasAgg(figure)
    for panel, (asset, axis) in zip(
        figure.subplots(2, 2).ravel(), ((0, 0), (0, 1), (1, 0), (1, 1))
    ):
        selected = [
            r
            for r in rows
            if r["asset"] == asset and r["inventory_axis"] == axis and r["side"] == "bid"
        ]
        panel.set(
            xlabel=f"Inventory {axis + 1} ({units['quantity']})",
            ylabel=f"Bond {asset + 1} bid offset ({units['price']})",
        )
        panel.grid(alpha=0.25)
        if not selected:
            panel.text(
                0.5, 0.5, "No admissible bid on this slice", transform=panel.transAxes, ha="center"
            )
            continue
        flow = selected[0]["flow"]
        for color, size in enumerate(sorted({r["size"] for r in selected})):
            points = [r for r in selected if r["size"] == size and r["flow"] == flow]
            x = [r[f"inventory_{axis + 1}"] for r in points]
            for key, style, label in (
                ("reference_offset", "-", "reference"),
                ("quadratic_offset", "--", "quadratic"),
            ):
                panel.plot(
                    x,
                    [r[key] for r in points],
                    style,
                    color=f"C{color}",
                    label=f"z={size:g} {label}",
                )
        for marker in source:
            if int(marker["asset"]) == asset and int(marker["inventory_axis"]) == axis:
                panel.errorbar(
                    float(marker[f"inventory_{axis + 1}"]),
                    float(marker["reference_offset"]),
                    yerr=float(marker["uncertainty"]),
                    fmt="o" if marker["policy"] == "numerical_reference" else "x",
                    color="black",
                    markersize=3,
                    capsize=2,
                )
        panel.legend(fontsize=7, ncol=2)
    title = "Initial bid slices at zero inventory in the other coordinate"
    if source:
        title += f"\nPDF circles: numerical; crosses: quadratic; size {source[0]['size']}"
    figure.suptitle(title, fontsize=11)
    figure.tight_layout()
    return figure


def _surface_figure(reference, quadratic, units):
    figure = Figure(figsize=(11, 8))
    FigureCanvasAgg(figure)
    q1, q2 = reference.inventories
    q = np.stack(np.meshgrid(q1, q2, indexing="ij"), axis=-1)
    bucket = next(
        b
        for b in reference.market.assets[0].sizes
        if b.size <= 2 * reference.config.inventory_limits[0]
    )
    flow = reference.market.assets[0].flows[0].name
    bid_surfaces = []
    for solution in (reference, quadratic):
        quotes = np.full(reference.values[0].shape, np.nan)
        for i, first in enumerate(q1):
            if (
                abs(project_inventory(float(first), bucket.size))
                > reference.config.inventory_limits[0]
            ):
                continue
            for j, second in enumerate(q2):
                quotes[i, j] = solution.quote(
                    0, (float(first), float(second)), 0, "bid", bucket.size, flow
                )
        bid_surfaces.append(quotes)
    surfaces = (reference.values[0], quadratic.value_at(0, q), *bid_surfaces)
    limits = [
        (min(np.nanmin(a), np.nanmin(b)), max(np.nanmax(a), np.nanmax(b)))
        for a, b in ((surfaces[0], surfaces[1]), (surfaces[2], surfaces[3]))
    ]
    for index, (axis, values, title) in enumerate(
        zip(
            figure.subplots(2, 2).ravel(),
            surfaces,
            (
                "Numerical value",
                "Quadratic value",
                "Numerical bond 1 bid",
                "Quadratic bond 1 bid",
            ),
        )
    ):
        minimum, maximum = limits[index // 2]
        plot = axis.pcolormesh(
            q1, q2, values.T, shading="auto", cmap="coolwarm", vmin=minimum, vmax=maximum
        )
        figure.colorbar(plot, ax=axis, label=units["cash"] if index < 2 else units["price"])
        axis.set(
            title=title,
            xlabel=f"Inventory 1 ({units['quantity']})",
            ylabel=f"Inventory 2 ({units['quantity']})",
        )
    figure.suptitle(f"Two-bond covariance benchmark, correlation={reference.market.correlation:g}")
    figure.tight_layout()
    return figure


def _correlation_figure(cases, tables, units):
    figure = Figure(figsize=(11, 4))
    FigureCanvasAgg(figure)
    for panel, asset, axis in zip(figure.subplots(1, 2), (0, 1), (1, 0)):
        for color, (case, rows) in enumerate(zip(cases, tables)):
            selected = [
                r
                for r in rows
                if r["asset"] == asset and r["inventory_axis"] == axis and r["side"] == "bid"
            ]
            if not selected:
                continue
            size, flow = selected[0]["size"], selected[0]["flow"]
            selected = [r for r in selected if r["size"] == size and r["flow"] == flow]
            for key, style, name in (
                ("reference_offset", "-", "reference"),
                ("quadratic_offset", "--", "quadratic"),
            ):
                panel.plot(
                    [r[f"inventory_{axis + 1}"] for r in selected],
                    [r[key] for r in selected],
                    style,
                    color=f"C{color}",
                    label=f"rho={case['correlation']:g} {name}",
                )
        panel.set(
            xlabel=f"Other bond inventory ({units['quantity']})",
            ylabel=f"Bond {asset + 1} bid offset ({units['price']})",
        )
        panel.grid(alpha=0.25)
        if panel.lines:
            panel.legend(fontsize=8)
        else:
            panel.text(
                0.5, 0.5, "No admissible bid on this slice", transform=panel.transAxes, ha="center"
            )
    figure.suptitle("Cross-inventory quote effects at zero own inventory")
    figure.tight_layout()
    return figure


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=Path("configs/two-bond-comparison.json"))
    parser.add_argument("--output-dir", type=Path, default=Path("results/two-bond-comparison"))
    args = parser.parse_args()
    try:
        data, market, config, source, markers = _load(args.config)
        cases, tables, rows, arrays, timing_cases = [], [], [], {}, []
        baseline = None
        for index, correlation in enumerate(data["correlations"]):
            model = replace(market, correlation=correlation)
            reference, quadratic = (
                solve_two_asset(model, config, **_NEWTON),
                solve_two_asset_quadratic(model, config),
            )
            refinements = []
            previous = reference
            for steps in data["refinement_steps"]:
                fine = solve_two_asset(model, replace(config, time_steps=steps), **_NEWTON)
                refinements.append(reference_refinement(previous, fine))
                previous = fine
            center = tuple(len(q) // 2 for q in reference.inventories)
            additive = (
                reference.values
                - reference.values[:, :, center[1], None]
                - reference.values[:, None, center[0], :]
                + reference.values[:, center[0], center[1], None, None]
            )
            cases.append(
                dict(
                    correlation=correlation,
                    covariance=model.covariance.tolist(),
                    grid=list(reference.values.shape),
                    max_scaled_residual=reference.max_scaled_residual,
                    max_iterations_used=reference.max_iterations_used,
                    errors=compare_two_asset(reference, quadratic),
                    max_additivity_error=float(np.max(abs(additive))),
                    refinement=refinements,
                )
            )
            table = quote_slices(reference, quadratic)
            tables.append(table)
            rows.extend(dict(case=index, correlation=correlation, **row) for row in table)
            for key, value in dict(
                inventory_1=reference.inventories[0],
                inventory_2=reference.inventories[1],
                times=reference.times,
                reference_values=reference.values[0],
                quadratic_values=quadratic.value_at(
                    0, np.stack(np.meshgrid(*reference.inventories, indexing="ij"), axis=-1)
                ),
                a=quadratic.a,
                b=quadratic.b,
                c=quadratic.c,
            ).items():
                arrays[f"case_{index}_{key}"] = value
            if baseline is None:
                baseline = reference, quadratic
            times = {}
            for label, solver in (
                ("numerical_reference", lambda: solve_two_asset(model, config, **_NEWTON)),
                ("quadratic_approximation", lambda: solve_two_asset_quadratic(model, config)),
            ):
                durations = []
                for _ in range(data["timing_repeats"]):
                    start = time.perf_counter()
                    solver()
                    durations.append(time.perf_counter() - start)
                times[label] = dict(
                    median=float(np.median(durations)),
                    minimum=min(durations),
                    maximum=max(durations),
                )
            timing_cases.append(
                dict(
                    correlation=correlation,
                    solve_seconds=times,
                    stored_value_bytes=reference.values.nbytes,
                    stored_coefficient_bytes=quadratic.a.nbytes
                    + quadratic.b.nbytes
                    + quadratic.c.nbytes,
                )
            )
            print(
                f"Compared correlation={correlation:g}, grid={reference.values.shape}", flush=True
            )
        reference, quadratic = baseline
        source_rows = _source_rows(markers, reference, quadratic)
        fingerprint = source_hash()
        summary = dict(
            scenario=data["scenario"],
            scope=data["scope"],
            units=data["units"],
            source_sha256=fingerprint,
            configuration=asdict(config),
            numerical_solver=dict(method="implicit Euler, damped sparse Newton", **_NEWTON),
            coefficient_solver=dict(
                method="DOP853, lot-scaled coefficients", rtol=1e-10, atol=1e-12
            ),
            environment=dict(
                python=platform.python_version(),
                numpy=np.__version__,
                scipy=scipy.__version__,
                matplotlib=matplotlib.__version__,
            ),
            source=source,
            source_comparison=dict(
                points=len(source_rows),
                max_absolute_error=max((abs(r["error"]) for r in source_rows), default=None),
                within_graphical_uncertainty=sum(
                    r["within_graphical_uncertainty"] for r in source_rows
                ),
            ),
            cases=cases,
        )
        timing = dict(
            source_sha256=fingerprint,
            platform=platform.platform(),
            python=platform.python_version(),
            warmups=1,
            repeats=data["timing_repeats"],
            unit="seconds",
            cases=timing_cases,
        )
        exports = {
            "config.json": json_text(data).encode(),
            "summary.json": json_text(summary).encode(),
            "timings.json": json_text(timing).encode(),
            "quotes.csv": csv_text(rows).encode(),
            "source-comparison.csv": csv_text(source_rows).encode(),
        }
        archive = io.BytesIO()
        np.savez_compressed(archive, **arrays)
        exports["values.npz"] = archive.getvalue()
        for filename, figure in (
            ("comparison.png", _comparison_figure(tables[0], source_rows, data["units"])),
            ("surfaces.png", _surface_figure(reference, quadratic, data["units"])),
            ("correlation.png", _correlation_figure(cases, tables, data["units"])),
        ):
            image = io.BytesIO()
            figure.savefig(image, format="png", dpi=150)
            exports[filename] = image.getvalue()
    except (ValueError, TypeError, KeyError, OSError, OverflowError) as error:
        parser.error(str(error))
    args.output_dir.mkdir(parents=True, exist_ok=True)
    for filename, content in exports.items():
        (args.output_dir / filename).write_bytes(content)
    print(f"Two-bond comparison written to {args.output_dir}")


if __name__ == "__main__":
    main()
