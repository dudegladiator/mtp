"""Forward-calibrated service comparisons with independent paired validation."""

import math
from dataclasses import asdict, replace

import numpy as np
from scipy.stats import t

from mtp.events import generate_tape
from mtp.forward import evaluate_policy
from mtp.hit_ratio import HitRatioTarget, QualityTarget, flow_service_weights
from mtp.inventory_control import solve_inventory
from mtp.policies import HitRatioPolicy, InventoryPolicy
from mtp.service_control import solve_service_control
from mtp.simulation import run_simulation
from mtp.statistics import mean_interval

SERVICE = "time_average_instantaneous_service"
METRICS = (
    "pnl",
    "economic_objective",
    "flow_cost",
    "inventory_exposure",
    "inventory_risk_cost",
    "filled_volume",
    "raw_time_average_instantaneous_service",
    SERVICE,
    "spread_revenue",
    "price_pnl",
    "terminal_cost",
)


def _forward(market, dealer, config, scoring, policy, steps):
    summary = evaluate_policy(
        market,
        policy,
        dealer,
        risk_aversion=config.risk_aversion,
        inventory_step=config.inventory_step,
        time_steps=steps,
        evaluation_target=scoring,
    ).summary()
    summary["economic_objective"] = summary["pnl"] - summary["inventory_risk_cost"]
    return summary


def _record(point):
    policy = point["policy"]
    return dict(
        construction_target=asdict(policy.solution.target),
        max_dual_residual=policy.solution.max_dual_residual,
        forward=point["forward"],
    )


class ServiceCurve:
    """One declared target family, scored under fixed reference quality weights."""

    def __init__(
        self, market, dealer, config, scoring, template, levels, *, model=None, forward_steps=60
    ):
        if not isinstance(scoring, QualityTarget) or scoring.strength != 0:
            raise ValueError("frontier scoring requires quality weights and zero service penalty")
        if len(levels) < 2 or any(a >= b for a, b in zip(levels, levels[1:])):
            raise ValueError("target levels must be strictly increasing with at least two values")
        for level in levels:
            replace(template, level=level)
        self.market, self.dealer, self.config = market, dealer, config
        self.scoring, self.template = scoring, template
        self.model = market if model is None else model
        self.levels, self.forward_steps = tuple(levels), forward_steps
        self.points = {}
        for level in self.levels:
            self.point(level)

    def point(self, level):
        if level not in self.points:
            policy = HitRatioPolicy(
                solve_service_control(self.model, self.config, replace(self.template, level=level))
            )
            self.points[level] = dict(
                policy=policy,
                forward=_forward(
                    self.market, self.dealer, self.config, self.scoring, policy, self.forward_steps
                ),
            )
        return self.points[level]

    @property
    def range(self):
        values = [self.points[level]["forward"][SERVICE] for level in self.levels]
        return [min(values), max(values)]

    def match(self, service, *, tolerance, max_iterations=24):
        """Bisect the first sampled crossing; never assume global monotonicity."""
        HitRatioTarget(service, 0)
        if not math.isfinite(tolerance) or tolerance <= 0:
            raise ValueError("service tolerance must be finite and positive")
        if type(max_iterations) is not int or max_iterations < 1:
            raise ValueError("matching iterations must be a positive integer")
        samples = [(level, self.points[level]["forward"][SERVICE]) for level in self.levels]
        for level, attained in samples:
            if abs(attained - service) <= tolerance:
                return self.point(level), dict(
                    target_level=level,
                    initial_bracket=[level, level],
                    iterations=0,
                    absolute_error=abs(attained - service),
                )
        for (left, low), (right, high) in zip(samples, samples[1:]):
            if (low - service) * (high - service) < 0:
                break
        else:
            raise ValueError("requested service is outside the sampled target range")
        bracket = [left, right]
        for iteration in range(1, max_iterations + 1):
            level = (left + right) / 2
            point = self.point(level)
            attained = point["forward"][SERVICE]
            if abs(attained - service) <= tolerance:
                return point, dict(
                    target_level=level,
                    initial_bracket=bracket,
                    iterations=iteration,
                    absolute_error=abs(attained - service),
                )
            if (low - service) * (attained - service) < 0:
                right = level
            else:
                left, low = level, attained
        raise ValueError("target matching did not reach the declared service tolerance")


def path_budget(pilot, half_width, minimum, maximum):
    """Choose one fixed final budget from pilot paired PnL/economic variation."""
    if (
        not math.isfinite(half_width)
        or half_width <= 0
        or type(minimum) is not int
        or type(maximum) is not int
        or not 2 <= minimum <= maximum
        or len(pilot) < 2
    ):
        raise ValueError("pilot budget needs positive precision, >=2 samples and valid path limits")
    deviations = {}
    for key in ("pnl", "economic_objective"):
        values = np.asarray([row[key] for row in pilot], dtype=float)
        if not np.all(np.isfinite(values)):
            raise ValueError("pilot samples must be finite")
        deviations[key] = float(values.std(ddof=1))
    for paths in range(minimum, maximum + 1):
        factor = float(t.ppf(0.975, paths - 1)) / math.sqrt(paths)
        projected = {key: factor * sd for key, sd in deviations.items()}
        if max(projected.values()) <= half_width:
            break
    return dict(
        paths=paths,
        requested_half_width=half_width,
        pilot_standard_deviations=deviations,
        projected_half_widths=projected,
        capped=max(projected.values()) > half_width,
    )


def _replay(market, dealer, config, scoring, policies, seeds, stage, desired):
    rows = []
    for seed in seeds:
        tape = generate_tape(market, seed)
        for name, policy in policies.items():
            summary = run_simulation(tape, policy, dealer, evaluation_target=scoring).summary(
                config.risk_aversion
            )
            summary["economic_objective"] = summary["pnl"] - summary["inventory_risk_cost"]
            row = dict(
                stage=stage,
                desired_service=desired,
                seed=seed,
                policy=name,
                **{key: summary[key] for key in METRICS},
                raw_hit_ratio=summary["size_weighted_hit_ratio"],
                quality_hit_ratio=summary["quality_adjusted_hit_ratio"],
                requested_volume=summary["requested_volume"],
                weighted_requested_volume=summary["weighted_requested_volume"],
                weighted_filled_volume=summary["weighted_filled_volume"],
            )
            for flow, values in summary["by_flow"].items():
                for key in ("requested_volume", "filled_volume", "flow_cost", "spread_revenue"):
                    row[f"flow_{flow}_{key}"] = values[key]
            rows.append(row)
    return rows


def _differences(rows):
    raw = [row for row in rows if row["policy"] == "raw"]
    quality = [row for row in rows if row["policy"] == "quality"]
    return [{key: b[key] - a[key] for key in METRICS} for a, b in zip(raw, quality, strict=True)]


def _numerical_check(curve, point):
    policy = point["policy"]
    strict = _forward(
        curve.market, curve.dealer, curve.config, curve.scoring, policy, 2 * curve.forward_steps
    )
    fine_config = replace(curve.config, time_steps=2 * curve.config.time_steps)
    fine_policy = HitRatioPolicy(
        solve_service_control(curve.model, fine_config, policy.solution.target)
    )
    fine = _forward(
        curve.market, curve.dealer, fine_config, curve.scoring, fine_policy, 2 * curve.forward_steps
    )
    offsets = policy.solution.controls_at(0, policy.solution.inventories).offsets
    fine_offsets = fine_policy.solution.controls_at(0, policy.solution.inventories).offsets
    active = np.isfinite(offsets)
    return dict(
        fine_time_steps=fine_config.time_steps,
        fine_forward_steps=2 * curve.forward_steps,
        forward_step_changes={key: strict[key] - point["forward"][key] for key in METRICS},
        control_time_changes={key: fine[key] - strict[key] for key in METRICS},
        fine_forward=fine,
        max_initial_quote_change=float(
            np.max(abs(offsets[active] - fine_offsets[active]), initial=0)
        ),
        max_dual_residual=fine_policy.solution.max_dual_residual,
    )


def compare_frontier(
    market,
    dealer,
    config,
    scoring,
    model,
    construction_weights,
    strength,
    levels,
    services,
    *,
    seed,
    pilot_paths,
    minimum_paths,
    maximum_paths,
    half_width,
    tolerance,
    forward_steps=60,
):
    """Match a raw/quality pair, choose a budget, then validate on disjoint seeds."""
    if type(seed) is not int or seed < 0 or type(pilot_paths) is not int or pilot_paths < 2:
        raise ValueError("seed must be nonnegative and pilot paths must be an integer >=2")
    if not math.isfinite(tolerance) or tolerance <= 0:
        raise ValueError("service tolerance must be finite and positive")
    path_budget([dict(pnl=0, economic_objective=0)] * 2, half_width, minimum_paths, maximum_paths)
    for service in services:
        HitRatioTarget(service, 0)
    curves = {
        "raw": ServiceCurve(
            market,
            dealer,
            config,
            scoring,
            HitRatioTarget(0.5, strength),
            levels,
            model=model,
            forward_steps=forward_steps,
        ),
        "quality": ServiceCurve(
            market,
            dealer,
            config,
            scoring,
            QualityTarget(0.5, strength, construction_weights),
            levels,
            model=model,
            forward_steps=forward_steps,
        ),
    }
    overlap = [max(c.range[0] for c in curves.values()), min(c.range[1] for c in curves.values())]
    risk = InventoryPolicy(solve_inventory(model, config))
    report = dict(
        actual_market=asdict(market),
        model_market=asdict(model),
        control_config=asdict(config),
        evaluation_target=asdict(scoring),
        strength=strength,
        tolerance=tolerance,
        forward_steps=forward_steps,
        sampled_ranges={name: c.range for name, c in curves.items()},
        overlapping_service_range=overlap if overlap[0] <= overlap[1] else None,
        risk_only=dict(forward=_forward(market, dealer, config, scoring, risk, forward_steps)),
        matches=[],
    )
    samples = []
    for desired in services:
        matched = dict(desired_service=desired)
        report["matches"].append(matched)
        if not overlap[0] <= desired <= overlap[1]:
            matched.update(
                status="outside_overlap", reason="No extrapolation beyond sampled ranges"
            )
            continue
        points, searches = {}, {}
        for name, curve in curves.items():
            points[name], searches[name] = curve.match(desired, tolerance=tolerance)
        policies = {name: p["policy"] for name, p in points.items()}
        pilot = _replay(
            market,
            dealer,
            config,
            scoring,
            policies,
            range(seed, seed + pilot_paths),
            "pilot",
            desired,
        )
        budget = path_budget(_differences(pilot), half_width, minimum_paths, maximum_paths)
        start = seed + pilot_paths
        final = _replay(
            market,
            dealer,
            config,
            scoring,
            policies,
            range(start, start + budget["paths"]),
            "validation",
            desired,
        )
        differences = _differences(final)
        paired = {key: mean_interval([r[key] for r in differences]) for key in METRICS}
        budget["observed_half_widths"] = {
            key: (paired[key]["upper"] - paired[key]["lower"]) / 2
            for key in ("pnl", "economic_objective")
        }
        records = {name: _record(point) for name, point in points.items()}
        for name in policies:
            rows = [r for r in final if r["policy"] == name]
            records[name]["monte_carlo"] = {
                key: mean_interval([r[key] for r in rows]) for key in METRICS
            }
            records[name]["realized_hit_ratios"] = {}
            for kind in ("raw", "quality"):
                values = [
                    r[kind + "_hit_ratio"] for r in rows if r[kind + "_hit_ratio"] is not None
                ]
                records[name]["realized_hit_ratios"][kind] = dict(
                    defined=len(values),
                    undefined=len(rows) - len(values),
                    interval=mean_interval(values) if len(values) >= 2 else None,
                    mean=float(np.mean(values)) if values else None,
                )
        checks = {name: _numerical_check(curves[name], p) for name, p in points.items()}
        matched.update(
            status="matched",
            calibration=searches,
            policies=records,
            budget=budget,
            pilot_seeds=list(range(seed, seed + pilot_paths)),
            validation_seeds=list(range(start, start + budget["paths"])),
            absolute_pair_service_error=abs(
                points["quality"]["forward"][SERVICE] - points["raw"]["forward"][SERVICE]
            ),
            forward_quality_minus_raw={
                key: points["quality"]["forward"][key] - points["raw"]["forward"][key]
                for key in METRICS
            },
            paired_quality_minus_raw=paired,
            numerical_checks=checks,
            fine_pair_service_error=abs(
                checks["quality"]["fine_forward"][SERVICE] - checks["raw"]["fine_forward"][SERVICE]
            ),
        )
        samples.extend(pilot + final)
    curve_rows = []
    for name, curve in curves.items():
        construction = flow_service_weights(model, curve.template)
        reference = flow_service_weights(market, scoring)
        for level, point in sorted(curve.points.items()):
            row = dict(
                policy=name,
                strength=strength,
                target_level=level,
                **{key: point["forward"][key] for key in METRICS},
            )
            for flow, estimated in zip(market.flows, model.flows, strict=True):
                row.update(
                    {
                        f"actual_cost_{flow.name}": flow.cost_per_unit,
                        f"estimated_cost_{flow.name}": estimated.cost_per_unit,
                        f"scoring_weight_{flow.name}": reference[flow.name],
                        f"construction_weight_{flow.name}": construction[flow.name],
                        f"service_{flow.name}": point["forward"]["by_flow"][flow.name][
                            "size_weighted_service"
                        ],
                    }
                )
            curve_rows.append(row)
    return report, samples, curve_rows
