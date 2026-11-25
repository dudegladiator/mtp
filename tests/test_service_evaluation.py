import math
from dataclasses import replace

import numpy as np
import pytest
from scipy.integrate import quad_vec

from mtp.accounting import DealerState, inventory_change, project_inventory
from mtp.events import RFQ, EventTape, Flow, MarketConfig, SizeBucket, generate_tape
from mtp.forward import evaluate_policy
from mtp.hit_ratio import HitRatioTarget, opportunity_volume, quote_marks
from mtp.inventory_control import ControlConfig, solve_inventory
from mtp.policies import FixedSpread, HitRatioPolicy, InventoryPolicy, QuadraticPolicy, QuoteContext
from mtp.quotes import LogisticQuoteModel
from mtp.service_control import solve_service_control, solve_service_quadratic
from mtp.simulation import DealerConfig, run_simulation


def test_two_state_baseline_service_penalty_is_analytic_and_does_not_change_cash():
    market = MarketConfig((SizeBucket(2, 4, LogisticQuoteModel(0, 1)),), (Flow("standard", 1),))
    dealer = DealerConfig(1, initial_inventory=-1)
    policy = FixedSpread(0.5)
    target = HitRatioTarget(0.4, 3)
    service = 1 / (1 + math.exp(0.5)) / 2
    penalty = 3 * 16 / 2 * (service - 0.4) ** 2
    law = evaluate_policy(market, policy, dealer, risk_aversion=0.4, service_target=target)
    summary = law.summary()
    assert summary["service_penalty"] == pytest.approx(penalty, abs=1e-9)
    assert summary["time_average_instantaneous_service"] == pytest.approx(service)
    assert summary["objective"] == pytest.approx(
        summary["pnl"] - summary["inventory_risk_cost"] - penalty
    )
    tape = EventTape(market, 0, (), 100)
    result = run_simulation(tape, policy, dealer, service_target=target).summary(0.4)
    assert result["service_penalty"] == pytest.approx(penalty, abs=1e-10)
    assert result["time_average_instantaneous_service"] == pytest.approx(service)
    assert result["pnl"] == 0 and result["final_cash"] == dealer.initial_cash
    assert result["objective"] == pytest.approx(-0.2 - penalty)
    assert result["size_weighted_hit_ratio"] is None


def test_target_forward_objective_matches_hjb_with_refinement_and_fair_baseline():
    market = MarketConfig((SizeBucket(1, 2),), (Flow("standard", 1, 0.1),))
    dealer = DealerConfig(2)
    target = HitRatioTarget(0.3, 5)
    errors = []
    for steps in (80, 160):
        config = ControlConfig(2, risk_aversion=0.3, time_steps=steps)
        solution = solve_service_control(market, config, target)
        law = evaluate_policy(
            market, HitRatioPolicy(solution), dealer, risk_aversion=0.3, time_steps=40
        )
        errors.append(abs(solution.value_at(0, 0) - law.summary()["objective"]))
    assert errors[1] < 0.6 * errors[0]
    assert errors[1] < 0.01
    baseline = InventoryPolicy(solve_inventory(market, config))
    risk = evaluate_policy(
        market, baseline, dealer, risk_aversion=0.3, service_target=target, time_steps=40
    )
    assert law.summary()["objective"] > risk.summary()["objective"] + 1e-4
    assert law.summary()["service_target"] == 0.3
    assert law.summary()["max_mass_error"] < 1e-9
    with pytest.raises(ValueError, match="target"):
        evaluate_policy(
            market, HitRatioPolicy(solution), dealer, service_target=HitRatioTarget(0.2, 5)
        )


def test_forward_penalty_averages_statewise_squared_deviations():
    market = MarketConfig((SizeBucket(1, 2, LogisticQuoteModel(0, 1)),), (Flow("standard", 1),))
    target = HitRatioTarget(0.3, 3)
    summary = evaluate_policy(
        market, FixedSpread(0), DealerConfig(1), service_target=target
    ).summary()
    # Center leaves at rate 2 and the boundary returns at rate 1.
    # Thus P(Q_t=0) = 1/3 + (2/3) exp(-3t), starting from zero.
    center_time = 1 / 3 + 2 * (1 - math.exp(-3)) / 9
    expected = 6 * (center_time * (0.5 - 0.3) ** 2 + (1 - center_time) * (0.25 - 0.3) ** 2)
    assert summary["service_penalty"] == pytest.approx(expected, abs=1e-9)
    assert summary["time_average_instantaneous_service"] == pytest.approx(
        0.25 + 0.25 * center_time, abs=1e-9
    )
    squared_average = 6 * (summary["time_average_instantaneous_service"] - target.level) ** 2
    assert summary["service_penalty"] > squared_average + 0.05


@pytest.mark.parametrize("solver", [solve_service_control, solve_service_quadratic])
def test_replay_service_integral_matches_independent_adaptive_quadrature(solver):
    market = MarketConfig((SizeBucket(1, 2),), (Flow("standard", 1, 0.1),))
    config = ControlConfig(2, risk_aversion=0.3, time_steps=40)
    target = HitRatioTarget(0.3, 5)
    solution = solver(market, config, target)
    policy = HitRatioPolicy(solution)
    dealer = DealerConfig(2, initial_cash=1000)
    tape = generate_tape(market, 31)
    result = run_simulation(tape, policy, dealer)
    W = opportunity_volume(market)

    def integrand(time, inventory):
        filled = 0.0
        for side, bucket, flow in quote_marks(market):
            if (
                abs(project_inventory(inventory, inventory_change(side, bucket.size)))
                > dealer.inventory_limit
            ):
                continue
            context = QuoteContext(
                RFQ(float(time), side, bucket.size, flow.name, 100),
                DealerState(inventory, 0),
                market.horizon,
                bucket.fill_model,
            )
            filled += (
                bucket.size
                * bucket.rate_per_side
                * flow.probability
                * float(bucket.fill_model.fill_probability(policy(context)))
            )
        service = filled / W
        return np.array([service, target.strength * W / 2 * (service - target.level) ** 2])

    expected = np.zeros(2)
    for left, right in zip(result.ledger, result.ledger[1:]):
        if right.time == left.time:
            continue
        points = solution.times[(solution.times > left.time) & (solution.times < right.time)]
        value, _ = quad_vec(
            lambda time: integrand(time, left.state.inventory),
            left.time,
            right.time,
            points=points,
            epsabs=1e-9,
            epsrel=1e-9,
        )
        expected += value
    summary = result.summary(0.3)
    assert summary["time_average_instantaneous_service"] == pytest.approx(expected[0], abs=1e-8)
    assert summary["service_penalty"] == pytest.approx(expected[1], abs=1e-8)
    assert summary["pnl_reconciliation_error"] == pytest.approx(0, abs=1e-10)
    with pytest.raises(ValueError, match="configuration"):
        run_simulation(tape, policy, replace(dealer, inventory_limit=3))


def test_target_evaluation_rejects_unverifiable_policy_overrides():
    market = MarketConfig((SizeBucket(1, 2),), (Flow("standard", 1),))
    with pytest.raises(ValueError, match="policy"):
        run_simulation(
            generate_tape(market, 0),
            lambda context: context.state.cash / 100,
            DealerConfig(2),
            service_target=HitRatioTarget(0.3, 2),
        )


def test_target_solutions_require_the_target_policy_wrapper():
    market = MarketConfig((SizeBucket(1, 2),), (Flow("standard", 1),))
    config = ControlConfig(2, time_steps=40)
    target = HitRatioTarget(0.3, 5)
    for wrapper, solver in (
        (InventoryPolicy, solve_service_control),
        (QuadraticPolicy, solve_service_quadratic),
    ):
        with pytest.raises(ValueError, match="HitRatioPolicy"):
            wrapper(solver(market, config, target))
