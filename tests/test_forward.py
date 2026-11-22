import math
from dataclasses import replace

import numpy as np
import pytest

from mtp.events import Flow, MarketConfig, SizeBucket, generate_tape
from mtp.forward import evaluate_policy
from mtp.inventory_control import ControlConfig, solve_inventory
from mtp.policies import FixedSpread, InventoryPolicy, QuadraticPolicy, static_quote
from mtp.quadratic_control import solve_quadratic
from mtp.quotes import LogisticQuoteModel
from mtp.simulation import DealerConfig, run_simulation


def market(rate=4, **kwargs):
    return MarketConfig(
        (SizeBucket(2, rate, LogisticQuoteModel(0, 1)),), (Flow("standard", 1, 0.1),), **kwargs
    )


def test_two_reachable_states_match_closed_form_probabilities_and_rewards():
    model = market(drift=0.2, volatility=1)
    result = evaluate_policy(
        model,
        FixedSpread(0.5),
        DealerConfig(1, initial_inventory=-1, terminal_cost_per_unit=0.3),
        risk_aversion=0.4,
    )
    rate = 4 / (1 + math.exp(0.5))
    decay = np.exp(-2 * rate * result.times)
    np.testing.assert_allclose(result.probabilities[:, 0], (1 + decay) / 2, atol=1e-9)
    np.testing.assert_allclose(result.probabilities[:, 1], 0, atol=1e-12)
    np.testing.assert_allclose(result.probabilities[:, 2], (1 - decay) / 2, atol=1e-9)
    summary = result.summary()
    assert summary["fills"] == pytest.approx(rate)
    assert summary["filled_volume"] == pytest.approx(2 * rate)
    assert summary["inventory_blocked"] == pytest.approx(4)
    assert summary["inventory_exposure"] == pytest.approx(1)
    assert summary["price_pnl"] == pytest.approx(-0.2 * (1 - decay[-1]) / (2 * rate))
    assert summary["pnl"] == pytest.approx(0.8 * rate + summary["price_pnl"] - 0.3)
    assert summary["objective"] == pytest.approx(summary["pnl"] - 0.2)
    assert summary["ratio_of_expected_volumes"] == pytest.approx(rate / 8)
    assert summary["max_mass_error"] < 1e-12
    with pytest.raises(ValueError):
        result.probabilities.setflags(write=True)


def test_no_arrivals_marks_drift_and_applies_risk_and_terminal_charge_once():
    result = evaluate_policy(
        market(0, drift=0.2, volatility=2),
        static_quote,
        DealerConfig(2, initial_inventory=2, terminal_cost_per_unit=0.3),
        risk_aversion=0.5,
    )
    summary = result.summary()
    assert summary["pnl"] == pytest.approx(-0.2)
    assert summary["objective"] == pytest.approx(-4.2)
    assert summary["ratio_of_expected_volumes"] is None


def test_policy_value_matches_hjb_under_time_refinement():
    model = MarketConfig((SizeBucket(1, 2, LogisticQuoteModel(0, 1)),), (Flow("standard", 1),))
    dealer = DealerConfig(2, terminal_cost_per_unit=0.1)
    errors = []
    for steps in (80, 160):
        solution = solve_inventory(
            model, ControlConfig(2, risk_aversion=0.3, terminal_cost_per_unit=0.1, time_steps=steps)
        )
        forward = evaluate_policy(model, InventoryPolicy(solution), dealer, risk_aversion=0.3)
        errors.append(abs(solution.value_at(0, 0) - forward.summary()["objective"]))
    assert errors[1] < 0.6 * errors[0]
    assert errors[1] < 0.002


def test_forward_rejects_price_or_cash_dependent_policies_and_mismatched_models():
    model = market()
    with pytest.raises(ValueError, match="policy"):
        evaluate_policy(
            model, lambda context: context.request.reference_price / 100, DealerConfig(2)
        )
    solution = solve_inventory(model, ControlConfig(2))
    with pytest.raises(ValueError, match="configuration"):
        evaluate_policy(model, InventoryPolicy(solution), DealerConfig(4))
    with pytest.raises(ValueError, match="align"):
        evaluate_policy(model, FixedSpread(0.5), DealerConfig(2, initial_inventory=0.5))


def test_forward_rejects_subclasses_that_can_override_the_supported_policy_behavior():
    class PriceDependentSpread(FixedSpread):
        def __call__(self, context):
            return context.request.reference_price / 100

    with pytest.raises(ValueError, match="unsupported policy"):
        evaluate_policy(market(), PriceDependentSpread(0.5), DealerConfig(2))


def test_seeded_replay_means_agree_with_forward_expectations_with_sampling_error():
    model = market(drift=0.2, volatility=1)
    policy = FixedSpread(0.5)
    dealer = DealerConfig(1, initial_inventory=-1, terminal_cost_per_unit=0.3)
    expected = evaluate_policy(model, policy, dealer, risk_aversion=0.4).summary()
    samples = [
        run_simulation(generate_tape(model, seed), policy, dealer).summary(0.4)
        for seed in range(256)
    ]
    for key in ("pnl", "objective", "fills", "final_inventory"):
        values = np.array([sample[key] for sample in samples])
        error = abs(values.mean() - expected[key])
        standard_error = values.std(ddof=1) / np.sqrt(len(values))
        assert error < 5 * standard_error + 1e-8


def test_quadratic_forward_law_matches_static_in_zero_risk_case_and_greedy_quotes():
    model = MarketConfig((SizeBucket(1, 2, LogisticQuoteModel(0, 1)),), (Flow("standard", 1),))
    dealer = DealerConfig(2)
    solution = solve_quadratic(model, ControlConfig(2, risk_aversion=0))
    approximate = evaluate_policy(model, QuadraticPolicy(solution), dealer)
    reference = evaluate_policy(model, static_quote, dealer)
    np.testing.assert_allclose(approximate.probabilities, reference.probabilities, atol=1e-12)
    assert approximate.summary()["pnl"] == pytest.approx(reference.summary()["pnl"])
    with pytest.raises(ValueError, match="configuration"):
        evaluate_policy(model, QuadraticPolicy(solution), DealerConfig(4))
    risky = solve_quadratic(model, ControlConfig(2, risk_aversion=0.3))
    actual = evaluate_policy(model, QuadraticPolicy(risky), dealer, risk_aversion=0.3)
    from mtp.accounting import DealerState
    from mtp.events import RFQ
    from mtp.policies import QuoteContext

    policy = QuadraticPolicy(risky)
    # At t=0 mass is at q=0: the initial derivative is lambda*f(delta*) on either side.
    h = actual.times[1]
    delta = policy(
        QuoteContext(
            RFQ(0, "bid", 1, "standard", 100), DealerState(0, 0), 1, model.sizes[0].fill_model
        )
    )
    rate = 2 * float(model.sizes[0].fill_model.fill_probability(delta))
    assert actual.probabilities[1, 3] / h == pytest.approx(rate, rel=0.03)


def test_quadratic_forward_law_is_invariant_to_inventory_independent_value_shifts():
    model = MarketConfig((SizeBucket(1, 2),), (Flow("standard", 1),))
    dealer = DealerConfig(2)
    solution = solve_quadratic(model, ControlConfig(2, risk_aversion=1, time_steps=40))
    shifted = solution.coefficients.copy()
    shifted[:, 2] += 1e16
    shifted_solution = replace(solution, coefficients=shifted)
    assert shifted_solution.quote(0, 0, "bid", 1, "standard") == solution.quote(
        0, 0, "bid", 1, "standard"
    )
    reference = evaluate_policy(model, QuadraticPolicy(solution), dealer, risk_aversion=1)
    actual = evaluate_policy(model, QuadraticPolicy(shifted_solution), dealer, risk_aversion=1)
    np.testing.assert_allclose(actual.probabilities, reference.probabilities, atol=1e-12)
    np.testing.assert_allclose(actual.totals, reference.totals, atol=1e-12)
