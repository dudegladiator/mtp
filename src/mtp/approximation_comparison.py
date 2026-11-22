"""Quote/value error diagnostics against a matched finite-inventory reference."""

import numpy as np

from mtp.forward import ForwardResult
from mtp.inventory_control import ControlSolution, _units
from mtp.quadratic_control import QuadraticSolution


def compare_solutions(
    reference: ControlSolution, quadratic: QuadraticSolution, occupation: ForwardResult
) -> dict:
    """Measure all admissible quotes and weight typical errors by reference occupancy.

    Uniform errors average configured marks and grid points equally. Occupied quote
    errors use RFQ arrival rates and flow probabilities, conditioned on admissibility.
    """
    if (
        reference.market != quadratic.market
        or reference.config != quadratic.config
        or occupation.market != reference.market
        or not np.array_equal(occupation.inventories, reference.inventories)
        or occupation.dealer.inventory_limit != reference.config.inventory_limit
        or occupation.dealer.terminal_cost_per_unit != reference.config.terminal_cost_per_unit
    ):
        raise ValueError("comparison configuration differs between solutions")
    times, q = reference.times, reference.inventories
    a, b, c = quadratic.coefficients.T
    values = -a[:, None] * q**2 - b[:, None] * q - c[:, None]
    value_error = values - reference.values
    mass = np.column_stack(
        [np.interp(times, occupation.times, column) for column in occupation.probabilities.T]
    )
    metrics = dict(
        max_value_error=float(np.max(abs(value_error))),
        uniform_value_rmse=float(np.sqrt(np.mean(value_error**2))),
        occupied_value_rmse=float(
            np.sqrt(
                np.trapezoid(np.sum(mass * value_error**2, axis=1), times)
                / reference.market.horizon
            )
        ),
    )
    total_square = count = weighted_square = weighted_count = 0.0
    maxima = dict(
        max_quote_error=None,
        max_quote_error_interior=None,
        max_quote_error_boundary=None,
        max_quote_error_late=None,
    )
    worst_quote = None
    for bucket in reference.market.sizes:
        jump = _units(bucket.size, reference.config.inventory_step, "request size")
        for sign in (1, -1):
            source = np.arange(max(0, -sign * jump), min(len(q), len(q) - sign * jump))
            target = source + sign * jump
            if not len(source):
                continue
            for flow in reference.market.flows:
                ref_slope = (
                    flow.cost_per_unit
                    + (reference.values[:, source] - reference.values[:, target]) / bucket.size
                )
                approx_slope = (
                    flow.cost_per_unit
                    + a[:, None] * (2 * sign * q[source] + bucket.size)
                    + sign * b[:, None]
                )
                error = bucket.fill_model.optimal_offset(
                    approx_slope
                ) - bucket.fill_model.optimal_offset(ref_slope)
                total_square += float(np.sum(error**2))
                count += error.size
                rate = bucket.rate_per_side * flow.probability
                weighted_square += rate * np.trapezoid(
                    np.sum(mass[:, source] * error**2, axis=1), times
                )
                weighted_count += rate * np.trapezoid(np.sum(mass[:, source], axis=1), times)
                i, j = np.unravel_index(np.argmax(abs(error)), error.shape)
                if (
                    maxima["max_quote_error"] is None
                    or abs(error[i, j]) > maxima["max_quote_error"]
                ):
                    worst_quote = dict(
                        time=float(times[i]),
                        inventory=float(q[source[j]]),
                        side="bid" if sign == 1 else "ask",
                        size=bucket.size,
                        flow=flow.name,
                    )
                regions = dict(
                    max_quote_error=abs(error),
                    max_quote_error_interior=abs(
                        error[:, abs(q[source]) <= reference.config.inventory_limit / 2]
                    ),
                    max_quote_error_boundary=abs(
                        error[:, abs(q[source]) >= 0.75 * reference.config.inventory_limit]
                    ),
                    max_quote_error_late=abs(error[times >= 0.9 * reference.market.horizon]),
                )
                for name, region in regions.items():
                    if region.size:
                        maxima[name] = max(maxima[name] or 0.0, float(np.max(region)))
    return (
        metrics
        | maxima
        | dict(
            worst_quote=worst_quote,
            uniform_quote_rmse=float(np.sqrt(total_square / count)) if count else None,
            occupied_quote_rmse=float(np.sqrt(weighted_square / weighted_count))
            if weighted_count
            else None,
        )
    )
