from dataclasses import replace

import numpy as np
import pytest
from scipy.linalg import expm

from mtp.accounting import DealerState
from mtp.events import RFQ, Flow, MarketConfig, SizeBucket, generate_tape
from mtp.forward import evaluate_policy
from mtp.hit_ratio import HitRatioTarget
from mtp.inventory_control import ControlConfig, solve_inventory
from mtp.policies import HitRatioPolicy, InventoryPolicy, QuoteContext, StationaryPolicy
from mtp.quotes import LogisticQuoteModel
from mtp.service_control import solve_service_control
from mtp.simulation import DealerConfig, run_simulation


@pytest.mark.parametrize("targeted", [False, True])
def test_frozen_quotes_match_independent_markov_chain_on_a_shorter_execution_horizon(targeted):
    model = MarketConfig((SizeBucket(1, 2),), (Flow("standard", 1, 0.1),), horizon=2)
    config = ControlConfig(1, time_steps=80)
    target = HitRatioTarget(0.3, 5)
    inner = (
        HitRatioPolicy(solve_service_control(model, config, target))
        if targeted
        else InventoryPolicy(solve_inventory(model, config))
    )
    policy = StationaryPolicy(inner, quote_time=0.5)
    market = replace(model, horizon=0.7)
    bucket = model.sizes[0]
    contexts = [
        QuoteContext(RFQ(t, "bid", 1, "standard", 100), DealerState(0, 0), 0.7, bucket.fill_model)
        for t in (0, 0.3, 0.7)
    ]
    assert policy(contexts[0]) == policy(contexts[1]) == policy(contexts[2])
    q = np.arange(-1, 2)
    generator = np.zeros((3, 3))
    for i, inventory in enumerate(q):
        for side, sign in (("bid", 1), ("ask", -1)):
            if abs(inventory + sign) > 1:
                continue
            offset = inner.solution.quote(0.5, int(inventory), side, 1, "standard")
            rate = 2 * bucket.fill_model.fill_probability(offset)
            generator[i, i + sign] += rate
            generator[i, i] -= rate
    expected = np.array([0, 1, 0]) @ expm(generator * 0.7)
    actual = evaluate_policy(market, policy, DealerConfig(1), service_target=target)
    np.testing.assert_allclose(actual.probabilities[-1], expected, atol=1e-10)
    replay = run_simulation(
        generate_tape(market, 3), policy, DealerConfig(1), service_target=target
    )
    assert np.isfinite(replay.summary()["objective"])


def test_stationary_wrapper_rejects_invalid_times_and_unverifiable_policies():
    market = MarketConfig((SizeBucket(1, 2),), (Flow("standard", 1),))
    policy = InventoryPolicy(solve_inventory(market, ControlConfig(1, time_steps=20)))
    for time in (-0.1, 1.1, np.nan):
        with pytest.raises(ValueError, match="time"):
            StationaryPolicy(policy, quote_time=time)
    with pytest.raises(ValueError, match="policy"):
        StationaryPolicy(lambda context: 0)


def test_high_rate_frozen_policy_preserves_probability_and_reward_balances():
    market = MarketConfig(
        tuple(
            SizeBucket(z, rate, LogisticQuoteModel(alpha, alpha))
            for z, rate, alpha in ((1, 500, 2), (5, 200, 1.5), (20, 50, 1))
        ),
        (Flow("standard", 1),),
    )
    solving = replace(market, horizon=0.25)
    solution = solve_service_control(
        solving, ControlConfig(100, risk_aversion=1, time_steps=750), HitRatioTarget(0.1, 0.1)
    )
    law = evaluate_policy(
        market,
        StationaryPolicy(HitRatioPolicy(solution)),
        DealerConfig(100),
        risk_aversion=1,
        time_steps=60,
    )
    assert law.probabilities.min() >= -1e-12
    assert law.summary()["max_mass_error"] < 1e-12
    assert law.summary()["filled_volume"] == pytest.approx(
        law.summary()["by_flow"]["standard"]["filled_volume"]
    )
