"""Running service penalties for the supported price-independent RFQ policies."""

import numpy as np

from mtp.accounting import project_inventory
from mtp.hit_ratio import flow_service_weights, opportunity_volume, quote_marks
from mtp.policies import (
    FixedSpread,
    HitRatioPolicy,
    InventoryPolicy,
    QuadraticPolicy,
    StationaryPolicy,
    base_policy,
    execution_market_matches,
    static_quote,
)
from mtp.service_control import inventory_menu


def service_target_for(policy, requested, *, evaluation_target=None):
    quoted = base_policy(policy)
    if isinstance(quoted, HitRatioPolicy):
        if type(quoted) is not HitRatioPolicy:
            raise ValueError("unsupported service policy override")
        if requested is not None and requested != quoted.solution.target:
            raise ValueError("evaluation target differs from the policy target")
        requested = quoted.solution.target
    if evaluation_target is not None:
        requested = evaluation_target
    if requested is not None and not (
        type(policy)
        in (FixedSpread, InventoryPolicy, QuadraticPolicy, HitRatioPolicy, StationaryPolicy)
        or policy is static_quote
    ):
        raise ValueError("service evaluation requires a supported price-independent policy")
    return requested


def validate_service_policy(policy, market, dealer, target=None):
    opportunity_volume(market, target)
    quoted = base_policy(policy)
    if isinstance(quoted, (InventoryPolicy, QuadraticPolicy, HitRatioPolicy)) and (
        not execution_market_matches(policy, market)
        or quoted.solution.config.inventory_limit != dealer.inventory_limit
        or quoted.solution.config.terminal_cost_per_unit != dealer.terminal_cost_per_unit
    ):
        raise ValueError("policy configuration differs from the service evaluation model")


def _instantaneous_service(policy, market, limit, time, inventory, target=None):
    t, q = np.broadcast_arrays(time, inventory)
    if isinstance(policy, StationaryPolicy):
        t = np.full(t.shape, policy.quote_time)
        policy = policy.policy
    marks = quote_marks(market)
    if isinstance(policy, HitRatioPolicy):
        offsets = policy.solution.controls_at(t, q).offsets
        active = np.isfinite(offsets)
    elif isinstance(policy, (InventoryPolicy, QuadraticPolicy)):
        slopes, active = inventory_menu(policy.solution, t, q)
        offsets = np.stack(
            [b.fill_model.optimal_offset(slopes[..., j]) for j, (_, b, _) in enumerate(marks)],
            axis=-1,
        )
    else:
        unique, inverse = np.unique(q, return_inverse=True)
        active = np.stack(
            [
                np.array(
                    [
                        abs(project_inventory(float(x), b.size if side == "bid" else -b.size))
                        <= limit
                        for x in unique
                    ]
                )[inverse].reshape(q.shape)
                for side, b, _ in marks
            ],
            axis=-1,
        )
        offsets = np.stack(
            [
                np.full(
                    t.shape,
                    policy.offset
                    if isinstance(policy, FixedSpread)
                    else b.fill_model.optimal_offset(),
                )
                for _, b, _ in marks
            ],
            axis=-1,
        )
    quality = flow_service_weights(market, target)
    filled = np.zeros(t.shape)
    for j, (_, bucket, flow) in enumerate(marks):
        probabilities = bucket.fill_model.fill_probability(
            np.where(active[..., j], offsets[..., j], 0)
        )
        filled += (
            active[..., j]
            * bucket.size
            * bucket.rate_per_side
            * flow.probability
            * probabilities
            * quality[flow.name]
        )
    return filled / opportunity_volume(market, target)


def integrate_service(policy, market, dealer, ledger, target):
    """Five-point Gauss-Legendre integration, split at RFQs and policy time knots."""
    times = np.array([entry.time for entry in ledger])
    inventories = np.array([entry.state.inventory for entry in ledger])
    knots = (
        policy.solution.times
        if isinstance(policy, (InventoryPolicy, QuadraticPolicy, HitRatioPolicy))
        else np.array([])
    )
    boundaries = np.unique(np.r_[times, knots])
    width = np.diff(boundaries) / 2
    center = boundaries[:-1] + width
    nodes, weights = np.polynomial.legendre.leggauss(5)
    samples = center[:, None] + width[:, None] * nodes
    state = inventories[np.searchsorted(times, samples, side="right") - 1]
    service = _instantaneous_service(policy, market, dealer.inventory_limit, samples, state, target)
    measure = width[:, None] * weights
    service_integral = float(np.sum(measure * service))
    penalty = (
        target.strength * opportunity_volume(market, target) / 2 * (service - target.level) ** 2
    )
    return float(np.sum(measure * penalty)), service_integral
