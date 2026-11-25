import math
from dataclasses import replace

import numpy as np
import pytest
from scipy.integrate import quad_vec

from mtp.accounting import DealerState, inventory_change, project_inventory
from mtp.events import RFQ, EventTape, Flow, MarketConfig, Opportunity, SizeBucket, generate_tape
from mtp.forward import evaluate_policy
from mtp.hit_ratio import HitRatioTarget, QualityTarget, quote_marks
from mtp.inventory_control import ControlConfig
from mtp.policies import FixedSpread, HitRatioPolicy, QuoteContext
from mtp.quotes import LogisticQuoteModel
from mtp.service_control import solve_service_control
from mtp.simulation import DealerConfig, run_simulation


def test_weighted_service_analytic_rewards_and_realized_denominators():
    model = MarketConfig(
        (SizeBucket(2, 4, LogisticQuoteModel(0, 1)),),
        (Flow("low", 0.75, 0.1), Flow("high", 0.25, 0.7)),
    )
    dealer = DealerConfig(1, initial_inventory=-1)
    policy = FixedSpread(0.5)
    target = QualityTarget(0.4, 3, (("low", 1), ("high", 0.2)))
    service = 1 / (1 + math.exp(0.5)) / 2
    W = 16 * 0.8
    penalty = 3 * W / 2 * (service - 0.4) ** 2
    summary = evaluate_policy(model, policy, dealer, service_target=target).summary()
    assert summary["weighted_requested_volume"] == pytest.approx(W)
    assert summary["time_average_instantaneous_service"] == pytest.approx(service)
    assert summary["raw_time_average_instantaneous_service"] == pytest.approx(service)
    assert summary["service_penalty"] == pytest.approx(penalty)
    assert summary["flow_cost"] == pytest.approx(4 * service)
    tape = EventTape(
        model,
        0,
        (
            Opportunity(RFQ(0.25, "bid", 2, "low", 100), 0),
            Opportunity(RFQ(0.75, "ask", 2, "high", 100), 0.99),
        ),
        100,
    )
    replay = run_simulation(tape, policy, dealer, service_target=target).summary()
    assert replay["weighted_requested_volume"] == pytest.approx(2.4)
    assert replay["quality_adjusted_hit_ratio"] == pytest.approx(2 / 2.4)
    assert replay["size_weighted_hit_ratio"] == 0.5
    assert replay["service_penalty"] == pytest.approx(penalty)
    assert replay["pnl"] == pytest.approx(0.8)
    assert replay["flow_cost"] == pytest.approx(0.2)
    empty = run_simulation(replace(tape, opportunities=()), policy, dealer, service_target=target)
    assert empty.summary()["quality_adjusted_hit_ratio"] is None
    assert empty.summary()["time_average_instantaneous_service"] == pytest.approx(service)
    zero_high = QualityTarget(0.4, 3, (("low", 1), ("high", 0)))
    high_only = replace(tape, opportunities=tape.opportunities[1:])
    result = run_simulation(high_only, policy, dealer, service_target=zero_high).summary()
    assert result["quality_adjusted_hit_ratio"] is None
    assert result["size_weighted_hit_ratio"] == 0


def test_explicit_common_evaluation_preserves_quotes_and_matches_independent_quadrature():
    model = MarketConfig((SizeBucket(1, 2),), (Flow("low", 0.7), Flow("high", 0.3, 0.8)))
    config = ControlConfig(2, risk_aversion=0.3, time_steps=40)
    raw = HitRatioTarget(0.3, 5)
    target = QualityTarget(0.3, 5, (("low", 1), ("high", 0.2)))
    policy = HitRatioPolicy(solve_service_control(model, config, raw))
    dealer = DealerConfig(2)
    tape = generate_tape(model, 31)
    plain = run_simulation(tape, policy, dealer)
    scored = run_simulation(tape, policy, dealer, evaluation_target=target)
    assert scored.ledger == plain.ledger
    assert scored.summary()["raw_time_average_instantaneous_service"] == pytest.approx(
        plain.summary()["time_average_instantaneous_service"], abs=1e-10
    )
    Wraw = 4
    W = 4 * 0.76

    def rates(time, inventory):
        raw_rate = weighted_rate = 0
        for side, bucket, flow in quote_marks(model):
            if abs(project_inventory(inventory, inventory_change(side, bucket.size))) > 2:
                continue
            context = QuoteContext(
                RFQ(float(time), side, 1, flow.name, 100),
                DealerState(inventory, 0),
                1,
                bucket.fill_model,
            )
            fill = (
                bucket.rate_per_side
                * flow.probability
                * bucket.fill_model.fill_probability(policy(context))
            )
            raw_rate += fill
            weighted_rate += fill * dict(target.weights)[flow.name]
        quality = weighted_rate / W
        return np.array([raw_rate / Wraw, quality, 5 * W / 2 * (quality - 0.3) ** 2])

    expected = np.zeros(3)
    for left, right in zip(scored.ledger, scored.ledger[1:]):
        if right.time == left.time:
            continue
        knots = policy.solution.times
        value, _ = quad_vec(
            lambda t: rates(t, left.state.inventory),
            left.time,
            right.time,
            points=knots[(knots > left.time) & (knots < right.time)],
            epsabs=1e-9,
            epsrel=1e-9,
        )
        expected += value
    s = scored.summary(0.3)
    assert s["raw_time_average_instantaneous_service"] == pytest.approx(expected[0], abs=1e-8)
    assert s["time_average_instantaneous_service"] == pytest.approx(expected[1], abs=1e-8)
    assert s["service_penalty"] == pytest.approx(expected[2], abs=1e-8)
    original_law = evaluate_policy(model, policy, dealer)
    common_law = evaluate_policy(model, policy, dealer, evaluation_target=target)
    np.testing.assert_allclose(original_law.probabilities, common_law.probabilities, atol=1e-8)
    assert policy.solution.target == raw
    with pytest.raises(ValueError, match="policy"):
        evaluate_policy(model, lambda context: 0, dealer, evaluation_target=target)
    with pytest.raises(ValueError, match="policy"):
        run_simulation(tape, lambda context: 0, dealer, evaluation_target=target)
    with pytest.raises(ValueError, match="target"):
        run_simulation(tape, policy, dealer, service_target=target)
    with pytest.raises(ValueError, match="target"):
        evaluate_policy(model, policy, dealer, service_target=target)


def test_weighted_hjb_forward_objective_converges_with_time_refinement():
    model = MarketConfig((SizeBucket(1, 2),), (Flow("low", 0.7), Flow("high", 0.3, 0.8)))
    target = QualityTarget.from_costs(model, 0.3, 5, sensitivity=2)
    errors = []
    for steps in (80, 160):
        solution = solve_service_control(
            model, ControlConfig(2, risk_aversion=0.3, time_steps=steps), target
        )
        summary = evaluate_policy(
            model,
            HitRatioPolicy(solution),
            DealerConfig(2),
            risk_aversion=0.3,
        ).summary()
        errors.append(abs(solution.value_at(0, 0) - summary["objective"]))
        assert summary["service_measure"] == "quality_adjusted"
        expected = sum(
            dict(target.weights)[f] * r["filled_volume"] for f, r in summary["by_flow"].items()
        )
        assert summary["time_average_instantaneous_service"] == pytest.approx(
            expected / summary["weighted_requested_volume"]
        )
    assert errors[1] < 0.6 * errors[0]
    assert errors[1] < 0.01
