"""Analysis helpers for flow-cost estimation robustness studies."""

import math
from dataclasses import asdict, replace

from mtp.hit_ratio import HitRatioTarget, QualityTarget
from mtp.service_frontier import METRICS, SERVICE, ServiceCurve


def match_estimation_point(
    market,
    dealer,
    config,
    *,
    estimated_high_cost,
    quality_sensitivity,
    strength,
    levels,
    desired_service,
    tolerance,
    forward_steps=60,
):
    """Match raw and quality families for one supplied high-flow cost estimate."""
    if tuple(flow.name for flow in market.flows) != ("low", "high"):
        raise ValueError("estimation study requires low and high flows")
    if not math.isfinite(estimated_high_cost) or estimated_high_cost < 0:
        raise ValueError("estimated high-flow cost must be finite and nonnegative")
    model = replace(
        market,
        flows=(market.flows[0], replace(market.flows[1], cost_per_unit=estimated_high_cost)),
    )
    scoring = QualityTarget.from_costs(market, 0.5, 0, sensitivity=quality_sensitivity)
    construction = QualityTarget.from_costs(model, 0.5, 0, sensitivity=quality_sensitivity)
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
            QualityTarget(0.5, strength, construction.weights),
            levels,
            model=model,
            forward_steps=forward_steps,
        ),
    }
    overlap = [
        max(curve.range[0] for curve in curves.values()),
        min(curve.range[1] for curve in curves.values()),
    ]
    result = dict(
        actual_high_cost=market.flows[1].cost_per_unit,
        estimated_high_cost=estimated_high_cost,
        estimation_error=estimated_high_cost - market.flows[1].cost_per_unit,
        scoring_weights=dict(scoring.weights),
        construction_weights=dict(construction.weights),
        sampled_ranges={name: curve.range for name, curve in curves.items()},
        overlapping_service_range=overlap if overlap[0] <= overlap[1] else None,
        desired_service=desired_service,
    )
    if not overlap[0] <= desired_service <= overlap[1]:
        result.update(status="outside_overlap", reason="No extrapolation beyond sampled ranges")
        return result

    points, calibration = {}, {}
    for name, curve in curves.items():
        points[name], calibration[name] = curve.match(desired_service, tolerance=tolerance)
    policies = {
        name: dict(
            construction_target=asdict(point["policy"].solution.target),
            max_dual_residual=point["policy"].solution.max_dual_residual,
            forward=point["forward"],
        )
        for name, point in points.items()
    }
    result.update(
        status="matched",
        calibration=calibration,
        policies=policies,
        absolute_pair_service_error=abs(
            points["quality"]["forward"][SERVICE] - points["raw"]["forward"][SERVICE]
        ),
        forward_quality_minus_raw={
            key: points["quality"]["forward"][key] - points["raw"]["forward"][key]
            for key in METRICS
        },
    )
    return result


def break_even_crossings(points):
    """Return exact zeros and sampled sign-change brackets without extrapolation."""
    points = list(points)
    if not points:
        raise ValueError("break-even analysis requires at least one sampled point")
    previous = None
    for estimate, difference in points:
        if (
            not math.isfinite(estimate)
            or estimate < 0
            or not math.isfinite(difference)
            or (previous is not None and estimate <= previous)
        ):
            raise ValueError("break-even points require ordered finite nonnegative estimates")
        previous = estimate

    crossings = []
    for estimate, difference in points:
        if difference == 0:
            crossings.append(
                dict(
                    kind="exact_sample",
                    bracket=[estimate, estimate],
                    differences=[difference, difference],
                    interpolated_estimate=estimate,
                )
            )
    for (left, low), (right, high) in zip(points, points[1:]):
        if low * high < 0:
            crossings.append(
                dict(
                    kind="sign_change",
                    bracket=[left, right],
                    differences=[low, high],
                    interpolated_estimate=left - low * (right - left) / (high - low),
                )
            )
    return sorted(crossings, key=lambda crossing: crossing["interpolated_estimate"])
