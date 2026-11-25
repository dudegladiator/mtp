# Controlled raw-target flow-cost comparison

```bash
uv run --locked python -m mtp.cli.compare_flow_costs
```

This is our synthetic two-flow experiment, not a source-paper reproduction or matched-attained-service frontier. The [method](../../docs/raw-target-studies.md) specifies actual costs versus quote estimates, common objective, denominators, and uncertainty.

The one-day scenario uses sizes 1/5/20, rates 5/2/0.5 per side, cap 20, volatility 1, risk aversion 0.03, and zero drift/terminal cost. Flow probabilities are 0.5 each. The low flow costs zero; high-flow per-unit costs are 0/0.2/0.8. The study crosses these gaps with target strengths 0/5/20, a preferred service level of 20%, 240 HJB steps, and 128 paired replay seeds (2026 to 2153).

## Highest-cost, strongest-target case

All policies pay the actual costs below. `raw_unaware` builds quotes using zero estimated costs. `risk_only` and `raw_informed` use actual flow costs. Every achieved objective is evaluated with the same actual market, risk, target, and strength within this case.

| Policy | Expected service | Expected net PnL | Expected charged flow costs | Expected common objective |
| --- | --- | --- | --- | --- |
| raw_informed | 14.2072% | -0.626347 | 1.781995 | -2.742773 |
| raw_unaware | 15.4783% | -1.941265 | 3.095668 | -3.427555 |
| risk_only | 4.5964% | 2.392290 | 0.534968 | -9.692066 |

Raw targeting increases service and lowers the common service penalty, but can reduce net PnL below zero. Cost information improves expected net PnL relative to the unaware raw policy here, while also changing attained service. It does not eliminate the cost of stronger targeting. At gap 0.8 and strength 20, the informed raw policy serves 19.5045% of low-flow requested volume and 8.9100% of high-flow requested volume. The unaware policy serves 15.4783% in both flows. Original requested-volume denominators include blocked RFQs.

![Forward expectations across actual cost gaps at strength 20](comparison.png)

![Flow-level expected service at strength 20](flow-service.png)

At zero actual costs, unaware and informed raw policies coincide exactly. At zero target strength, informed raw and cost-aware risk-only policies coincide. Zero strength does not erase an information difference when costs are nonzero.

## Paired replay uncertainty

The following is informed raw minus unaware raw objective, using within-path differences on the same RFQ tapes. Student 95% intervals use independent paths as the sampling unit. The first 32 seeds were a variance pilot; the final saved study uses the fixed 128-path budget. All cases and metrics are retained in JSON/CSV, including neutral or negative sample estimates.

| Cost gap | Strength | Paired objective difference | Approximate 95% interval |
| --- | --- | --- | --- |
| 0 | 0 | 0.000000 | [0.000000, 0.000000] |
| 0 | 5 | 0.000000 | [0.000000, 0.000000] |
| 0 | 20 | 0.000000 | [0.000000, 0.000000] |
| 0.2 | 0 | 0.010733 | [-0.554395, 0.575861] |
| 0.2 | 5 | -0.245663 | [-0.699057, 0.207731] |
| 0.2 | 20 | -0.081565 | [-0.580039, 0.416910] |
| 0.8 | 0 | 0.318077 | [-0.349180, 0.985334] |
| 0.8 | 5 | 0.313052 | [-0.631829, 1.257933] |
| 0.8 | 20 | 0.615967 | [-0.175525, 1.407460] |

Every nonzero-cost interval above contains zero at this budget. The expected forward-law advantage and finite-sample estimates have different precision; the table does not establish a statistically positive information effect uniformly. For comparison, at gap 0.8/strength 20, informed raw minus equally informed risk-only objective has paired mean 7.746005 and interval [6.277436, 9.214574], largely reflecting the baseline's common service penalty rather than a net-PnL gain. The mean intervals are marginal and cases reuse seeds.

These experiments hold the preferred target and penalty fixed. Because attained service differs, they cannot isolate the effect of a quality-weighted objective. Quality targeting and later service-frontier matching remain separate work.

## Files

| File | Contents |
| --- | --- |
| `config.json`, `study.json` | Effective scenario, units, cost gaps, strengths, grid and sample budget |
| `summary.json` | Actual markets, policy cost estimates, forward metrics, per-flow accounting, mean intervals, paired differences and source fingerprint |
| `samples.csv` | All path metrics plus original requested volume, filled volume, spread revenue and actual cost by flow |
| `comparison.png`, `flow-service.png` | Forward expectations at the largest configured strength |
| `timings.json` | Separate single-run computation durations |

Six generated files other than `timings.json` are deterministic in the locked environment. See [verification](../../docs/reviews/raw-target-studies.md).
