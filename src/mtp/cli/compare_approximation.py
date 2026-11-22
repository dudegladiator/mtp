"""Compare the single-bond quadratic policy with a refined finite-inventory reference."""

import argparse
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

from mtp.approximation_comparison import compare_solutions
from mtp.events import generate_tape
from mtp.forward import evaluate_policy
from mtp.inventory_control import ControlConfig, solve_inventory
from mtp.policies import InventoryPolicy, QuadraticPolicy
from mtp.quadratic_control import solve_quadratic
from mtp.reporting import comparison_figure, csv_text, json_text, quote_rows, source_hash
from mtp.scenario import load_scenario
from mtp.simulation import run_simulation
from mtp.statistics import mean_interval

_METRICS = ("pnl", "objective", "inventory_exposure", "fills", "filled_volume", "final_inventory")


def _measure(function, repeats):
    function()
    durations = []
    for _ in range(repeats):
        start = time.perf_counter_ns()
        function()
        durations.append((time.perf_counter_ns() - start) / 1e9)
    return dict(median=float(np.median(durations)), minimum=min(durations), maximum=max(durations))


def _timings(reference, quadratic, repeats):
    candidates = []
    for row in quote_rows(
        reference, [0, reference.market.horizon / 2, 0.95 * reference.market.horizon]
    ):
        for side in ("bid", "ask"):
            if row[side + "_offset"] is not None:
                candidates.append((row["time"], row["inventory"], side, row["size"], row["flow"]))
    queries = [
        candidates[i]
        for i in np.linspace(0, len(candidates) - 1, min(128, len(candidates)), dtype=int)
    ]
    result = dict(
        warmups=1,
        repeats=repeats,
        unit="seconds",
        source_sha256=source_hash(),
        platform=platform.platform(),
        machine=platform.machine(),
        processor=platform.processor(),
        python=platform.python_version(),
        quote_queries=queries,
    )
    for name, solution, solver in (
        ("numerical_reference", reference, solve_inventory),
        ("quadratic_approximation", quadratic, solve_quadratic),
    ):
        result[name] = dict(
            solve_seconds=_measure(lambda: solver(solution.market, solution.config), repeats),
            quote_batch_seconds=_measure(
                lambda: [solution.quote(*query) for query in queries], repeats
            ),
            stored_value_bytes=int(
                reference.values.nbytes
                if name == "numerical_reference"
                else quadratic.coefficients.nbytes
            ),
        )
    return result


def _run_case(name, market, dealer, control, seed, paths):
    quadratic = solve_quadratic(market, control)
    reference = solve_inventory(market, control)
    coarse = solve_inventory(market, replace(control, time_steps=control.time_steps // 2))
    fine_quotes = quote_rows(reference, [0])
    coarse_quotes = quote_rows(coarse, [0])
    quote_change = max(
        abs(a[key] - b[key])
        for a, b in zip(fine_quotes, coarse_quotes)
        for key in ("bid_offset", "ask_offset")
        if a[key] is not None
    )
    policies = {
        "numerical_reference": InventoryPolicy(reference),
        "quadratic_approximation": QuadraticPolicy(quadratic),
    }
    laws = {
        name: evaluate_policy(
            market,
            policy,
            dealer,
            risk_aversion=control.risk_aversion,
            inventory_step=control.inventory_step,
            time_steps=60,
        )
        for name, policy in policies.items()
    }
    samples = []
    replay = None
    for offset in range(paths):
        tape = generate_tape(market, seed + offset)
        results = {
            label: run_simulation(tape, policy, dealer) for label, policy in policies.items()
        }
        if replay is None:
            replay = results
        for label, result in results.items():
            metrics = result.summary(control.risk_aversion)
            samples.append(
                dict(
                    case=name,
                    seed=seed + offset,
                    policy=label,
                    **{key: metrics[key] for key in _METRICS},
                )
            )
    monte_carlo = {
        label: {
            key: mean_interval([row[key] for row in samples if row["policy"] == label])
            for key in _METRICS
        }
        for label in policies
    }
    paired = {}
    for key in ("pnl", "objective", "inventory_exposure"):
        left = [row[key] for row in samples if row["policy"] == "quadratic_approximation"]
        right = [row[key] for row in samples if row["policy"] == "numerical_reference"]
        paired[key] = mean_interval(np.array(left) - right)
    summary = dict(
        parameters=dict(market=asdict(market), dealer=asdict(dealer), control=asdict(control)),
        errors=compare_solutions(reference, quadratic, laws["numerical_reference"]),
        numerical_refinement=dict(
            coarse_steps=coarse.config.time_steps,
            fine_steps=control.time_steps,
            max_value_change=float(np.max(abs(coarse.values - reference.values[::2]))),
            max_initial_quote_change=quote_change,
        ),
        initial_value=dict(
            numerical_reference=reference.value_at(0, dealer.initial_inventory),
            quadratic_approximation=float(quadratic.value_at(0, dealer.initial_inventory)),
        ),
        forward={label: law.summary() for label, law in laws.items()},
        monte_carlo=monte_carlo,
        paired_quadratic_minus_reference=paired,
    )
    curves = {}
    indices = np.unique(np.linspace(0, control.time_steps, 25, dtype=int))
    values = np.array(
        [quadratic.value_at(t, reference.inventories) for t in reference.times[indices]]
    )
    for key, value in dict(
        times=reference.times[indices],
        inventories=reference.inventories,
        reference_values=reference.values[indices],
        quadratic_values=values,
        coefficients=quadratic.coefficients[indices],
    ).items():
        curves[name + "_" + key] = value
    quotes = []
    for row in quote_rows(reference, [0, 0.95 * market.horizon]):
        for side in ("bid", "ask"):
            if row[side + "_offset"] is None:
                continue
            approx = quadratic.quote(row["time"], row["inventory"], side, row["size"], row["flow"])
            quotes.append(
                dict(
                    case=name,
                    time=row["time"],
                    inventory=row["inventory"],
                    size=row["size"],
                    flow=row["flow"],
                    side=side,
                    reference_offset=row[side + "_offset"],
                    quadratic_offset=approx,
                    error=approx - row[side + "_offset"],
                )
            )
    return summary, samples, quotes, curves, reference, quadratic, replay


def _figures(reference, quadratic, cases, units):
    figure = Figure(figsize=(11, 4))
    FigureCanvasAgg(figure)
    value_axis, quote_axis = figure.subplots(1, 2)
    q = reference.inventories
    value_axis.plot(q, reference.values[0], label="numerical reference")
    value_axis.plot(q, quadratic.value_at(0, q), "--", label="quadratic approximation")
    value_axis.set_xlabel(f"Inventory ({units['quantity']})")
    value_axis.set_ylabel(f"Initial value correction ({units['cash']})")
    bucket = next(
        bucket
        for bucket in reference.market.sizes
        if bucket.size <= 2 * reference.config.inventory_limit
    )
    flow = reference.market.flows[0].name
    for side, style in (("bid", "-"), ("ask", "--")):
        positions = [
            x
            for x in q
            if abs(x + (bucket.size if side == "bid" else -bucket.size))
            <= reference.config.inventory_limit
        ]
        for solution, color, label in (
            (reference, "C0", "reference"),
            (quadratic, "C1", "quadratic"),
        ):
            quote_axis.plot(
                positions,
                [solution.quote(0, float(x), side, bucket.size, flow) for x in positions],
                linestyle=style,
                color=color,
                label=f"{label} {side}",
            )
    quote_axis.set_xlabel(f"Inventory ({units['quantity']})")
    quote_axis.set_ylabel(f"Size-{bucket.size} offset ({units['price']})")
    for axis in (value_axis, quote_axis):
        axis.grid(alpha=0.25)
        axis.legend(fontsize=8)
    figure.suptitle("Initial single-bond value and quote comparison")
    figure.tight_layout()
    accuracy = Figure(figsize=(11, 4))
    FigureCanvasAgg(accuracy)
    heat_axis, bar_axis = accuracy.subplots(1, 2)
    a, b, _ = quadratic.coefficients.T
    step = int(round(bucket.size / reference.config.inventory_step))
    ref_slope = (reference.values[:, :-step] - reference.values[:, step:]) / bucket.size
    approx_slope = a[:, None] * (2 * q[:-step] + bucket.size) + b[:, None]
    cost = reference.market.flows[0].cost_per_unit
    error = bucket.fill_model.optimal_offset(
        cost + approx_slope
    ) - bucket.fill_model.optimal_offset(cost + ref_slope)
    bound = float(np.max(abs(error))) or 1
    heat = heat_axis.pcolormesh(
        reference.times,
        q[:-step],
        error.T,
        shading="auto",
        cmap="coolwarm",
        vmin=-bound,
        vmax=bound,
    )
    accuracy.colorbar(heat, ax=heat_axis, label="Quadratic minus reference offset")
    heat_axis.set_xlabel(f"Time ({units['time']})")
    heat_axis.set_ylabel(f"Inventory ({units['quantity']})")
    heat_axis.set_title(f"Size-{bucket.size} bid error")
    names = list(cases)
    positions = np.arange(len(names))
    for shift, key, label in (
        (-0.18, "max_quote_error", "maximum"),
        (0.18, "occupied_quote_rmse", "occupation-weighted RMSE"),
    ):
        errors = [cases[name]["errors"][key] for name in names]
        bar_axis.bar(
            positions + shift,
            [np.nan if error is None else error for error in errors],
            width=0.36,
            label=label,
        )
        for position, error in zip(positions, errors):
            if error is None:
                bar_axis.text(position + shift, 0, "N/A", ha="center", va="bottom", fontsize=8)
    bar_axis.set_xticks(positions, [name.replace("_", "\n") for name in names])
    bar_axis.set_ylabel(f"Offset error ({units['price']})")
    bar_axis.legend(fontsize=8)
    bar_axis.grid(axis="y", alpha=0.25)
    accuracy.suptitle("Global and reference-occupation-weighted quote errors")
    accuracy.tight_layout()
    return figure, accuracy


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=Path("configs/quadratic-comparison.json"))
    parser.add_argument("--study", type=Path, default=Path("configs/approximation-study.json"))
    parser.add_argument("--seed", type=int)
    parser.add_argument("--output-dir", type=Path, default=Path("results/approximation-comparison"))
    args = parser.parse_args()
    try:
        config, market, dealer = load_scenario(args.config, args.seed)
        study = json.loads(args.study.read_text())
        if set(study) != {
            "risk_aversion",
            "inventory_step",
            "time_steps",
            "paths",
            "timing_repeats",
            "cases",
        }:
            raise ValueError(
                "study must declare risk_aversion, inventory_step, time_steps, "
                "paths, timing_repeats, cases"
            )
        for key, minimum in (("paths", 2), ("timing_repeats", 1), ("time_steps", 2)):
            if type(study[key]) is not int or study[key] < minimum:
                raise ValueError(f"{key} must be an integer >= {minimum}")
        if study["time_steps"] % 2:
            raise ValueError("time_steps must be even for reference refinement")
        if dealer.terminal_cost_per_unit != 0:
            raise ValueError("comparison requires zero terminal cost")
        names = []
        for case in study["cases"]:
            if (
                set(case) != {"name", "inventory_limit", "horizon", "drift"}
                or not isinstance(case["name"], str)
                or not case["name"].isidentifier()
            ):
                raise ValueError(
                    "each case needs a valid name, inventory_limit, horizon, and drift"
                )
            names.append(case["name"])
        if not names or len(names) != len(set(names)):
            raise ValueError("case names must be nonempty and unique")
        cases = {}
        samples = []
        quotes = []
        curves = {}
        baseline = None
        for case in study["cases"]:
            case_market = replace(market, horizon=case["horizon"], drift=case["drift"])
            case_dealer = replace(dealer, inventory_limit=case["inventory_limit"])
            if min(b.size for b in case_market.sizes) > 2 * case_dealer.inventory_limit:
                raise ValueError("comparison needs an admissible request size")
            control = ControlConfig(
                case_dealer.inventory_limit,
                study["inventory_step"],
                study["risk_aversion"],
                study["time_steps"],
            )
            result = _run_case(
                case["name"], case_market, case_dealer, control, config["seed"], study["paths"]
            )
            record, rows, quote_data, tables, reference, quadratic, replay = result
            cases[case["name"]] = record
            samples.extend(rows)
            quotes.extend(quote_data)
            curves.update(tables)
            if baseline is None:
                baseline = (reference, quadratic, replay)
            print(f"Compared {case['name']}: {study['paths']} shared tapes", flush=True)
        reference, quadratic, replay = baseline
        summary = dict(
            scope="Independently specified single-bond adaptation of BEGV Model B",
            seed=config["seed"],
            seeds=list(range(config["seed"], config["seed"] + study["paths"])),
            source_sha256=source_hash(),
            units=config["units"],
            environment=dict(
                python=platform.python_version(),
                numpy=np.__version__,
                scipy=scipy.__version__,
                matplotlib=matplotlib.__version__,
            ),
            coefficient_solver=dict(method="DOP853", rtol=1e-10, atol=1e-12),
            forward_solver=dict(method="DOP853", time_steps=60, rtol=1e-8, atol=1e-10),
            cases=cases,
        )
        timings = _timings(reference, quadratic, study["timing_repeats"])
        exports = {
            "config.json": json_text(config).encode(),
            "study.json": json_text(study).encode(),
            "summary.json": json_text(summary).encode(),
            "samples.csv": csv_text(samples).encode(),
            "quotes.csv": csv_text(quotes).encode(),
            "timings.json": json_text(timings).encode(),
        }
        archive = io.BytesIO()
        np.savez_compressed(archive, **curves)
        exports["curves.npz"] = archive.getvalue()
        comparison, accuracy = _figures(reference, quadratic, cases, config["units"])
        for filename, figure in (
            ("comparison.png", comparison),
            ("accuracy.png", accuracy),
            ("simulation.png", comparison_figure(replay, config)),
        ):
            image = io.BytesIO()
            figure.savefig(image, format="png", dpi=150)
            exports[filename] = image.getvalue()
    except (ValueError, TypeError, KeyError, OSError, OverflowError) as error:
        parser.error(str(error))
    args.output_dir.mkdir(parents=True, exist_ok=True)
    for filename, content in exports.items():
        (args.output_dir / filename).write_bytes(content)
    print(f"Comparison written to {args.output_dir}")


if __name__ == "__main__":
    main()
