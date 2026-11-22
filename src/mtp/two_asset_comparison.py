"""Matched two-asset errors, reference refinement, and initial quote slices."""

from dataclasses import replace

import numpy as np

from mtp.accounting import project_inventory
from mtp.two_asset import inventory_grid, transitions


def compare_two_asset(reference, quadratic):
    if reference.market != quadratic.market or reference.config != quadratic.config:
        raise ValueError("comparison configuration differs between solutions")
    _, q = inventory_grid(reference.config)
    values = reference.values.reshape(len(reference.times), -1)
    approximation = (
        -np.einsum("ni,tij,nj->tn", q, quadratic.a, q) - quadratic.b @ q.T - quadratic.c[:, None]
    )
    error = approximation - values
    metrics = dict(
        max_value_error=float(np.max(abs(error))),
        uniform_value_rmse=float(np.sqrt(np.mean(error**2))),
    )
    maximum = total_square = count = 0
    worst = None
    for asset, bucket, flow, sign, source, target in transitions(
        reference.market, reference.config
    ):
        slope = flow.cost_per_unit + (values[:, source] - values[:, target]) / bucket.size
        approx_slope = (
            flow.cost_per_unit
            + 2 * sign * (quadratic.a[:, asset] @ q[source].T)
            + bucket.size * quadratic.a[:, asset, asset, None]
            + sign * quadratic.b[:, asset, None]
        )
        difference = bucket.fill_model.optimal_offset(
            approx_slope
        ) - bucket.fill_model.optimal_offset(slope)
        total_square += float(np.sum(difference**2))
        count += difference.size
        i, j = np.unravel_index(np.argmax(abs(difference)), difference.shape)
        if worst is None or abs(difference[i, j]) > maximum:
            maximum = float(abs(difference[i, j]))
            worst = dict(
                time=float(reference.times[i]),
                inventory=q[source[j]].tolist(),
                asset=asset,
                side="bid" if sign == 1 else "ask",
                size=bucket.size,
                flow=flow.name,
            )
    return metrics | dict(
        max_quote_error=maximum if count else None,
        uniform_quote_rmse=float(np.sqrt(total_square / count)) if count else None,
        worst_quote=worst,
    )


def reference_refinement(coarse, fine):
    if (
        coarse.market != fine.market
        or replace(coarse.config, time_steps=fine.config.time_steps) != fine.config
        or fine.config.time_steps % coarse.config.time_steps
    ):
        raise ValueError("reference refinement requires matched grids and divisible time steps")
    values, refined = coarse.values[0].ravel(), fine.values[0].ravel()
    maximum = 0.0
    for _, bucket, flow, _, source, target in transitions(coarse.market, coarse.config):
        left = flow.cost_per_unit + (values[source] - values[target]) / bucket.size
        right = flow.cost_per_unit + (refined[source] - refined[target]) / bucket.size
        maximum = max(
            maximum,
            float(
                np.max(
                    abs(
                        bucket.fill_model.optimal_offset(left)
                        - bucket.fill_model.optimal_offset(right)
                    )
                )
            ),
        )
    factor = fine.config.time_steps // coarse.config.time_steps
    return dict(
        time_steps=fine.config.time_steps,
        compared_to_steps=coarse.config.time_steps,
        max_value_change=float(np.max(abs(coarse.values - fine.values[::factor]))),
        max_initial_quote_change=maximum,
        max_scaled_residual=fine.max_scaled_residual,
        max_iterations_used=fine.max_iterations_used,
    )


def quote_slices(reference, quadratic):
    rows = []
    for axis, positions in enumerate(reference.inventories):
        for position in positions:
            q = [0.0, 0.0]
            q[axis] = float(position)
            for asset, specification in enumerate(reference.market.assets):
                for bucket in specification.sizes:
                    for flow in specification.flows:
                        for side, sign in (("bid", 1), ("ask", -1)):
                            if (
                                abs(project_inventory(q[asset], sign * bucket.size))
                                > reference.config.inventory_limits[asset]
                            ):
                                continue
                            args = (0, q, asset, side, bucket.size, flow.name)
                            left, right = reference.quote(*args), quadratic.quote(*args)
                            rows.append(
                                dict(
                                    inventory_axis=axis,
                                    inventory_1=q[0],
                                    inventory_2=q[1],
                                    asset=asset,
                                    size=bucket.size,
                                    flow=flow.name,
                                    side=side,
                                    reference_offset=left,
                                    quadratic_offset=right,
                                    error=right - left,
                                )
                            )
    return rows
