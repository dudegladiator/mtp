# Equally informed quality-target comparison

```bash
uv run --locked python -m mtp.cli.compare_quality
```

This is a declared synthetic implementation of Niang's N2026 weighted service mechanism, with attribution and derivation in [the method](../../docs/quality-targeting.md). It does not replicate the larger source tables. The [verification record](../../docs/reviews/quality-targeting.md) covers independent optimization, reductions, accounting and reproduction.

The one-day scenario uses sizes 1/5/20, per-side rates 5/2/0.5, equal low/high flow probabilities, costs 0/0.8, volatility 1, inventory cap 20, zero drift/terminal cost, and risk aversion 0.03. All policies know those costs. The preferred service level is 20%, strengths are 0/5/20, and quality sensitivities are 0/1/3. Every case uses 128 shared path seeds (2026 to 2153), with 240 HJB steps and 480/960-step refinements.

## Strongest weighting and target penalty

At sensitivity 3, weights are 1 and exp(-2.4), approximately 0.090718. Original raw request intensity is 50 asset units/day; weighted intensity is 27.267949. All policies are evaluated with this same weighted denominator and quality penalty within this case. Their different construction targets are recorded separately.

| Policy | Expected raw service | Expected quality service | Expected net PnL | Actual flow costs | Common quality objective |
| --- | --- | --- | --- | --- | --- |
| quality | 9.5817% | 15.2813% | 1.193909 | 0.548971 | 0.251971 |
| raw | 14.2072% | 18.6233% | -0.626347 | 1.781995 | -1.119391 |
| risk_only | 4.5964% | 6.1984% | 2.392290 | 0.534968 | -3.021808 |

PnL and objective use generic currency units. The objective subtracts inventory risk and the same expected statewise quality-service penalty from each policy's net marked PnL. The risk-only policy has the highest cash PnL in this case but provides much less service; quality targeting improves the common penalized objective rather than dominating every economic metric.

The quality policy has higher net PnL than the raw-target policy here, while providing less attained quality service (15.28% versus 18.62%) and less raw service (9.58% versus 14.21%). Its low-flow service falls from 19.50% to 16.42%, and high-flow service falls from 8.91% to 2.74%. The cheaper flow's share of filled volume rises from 68.64% to 85.68%. This is concentration in cheaper flow with lower total trading, not an increase in absolute low-flow service.

These are fixed-preference comparisons. They do not establish a PnL improvement at matched attained service. Quality sensitivity also changes the metric and penalty normalization, so cross-sensitivity objective values are not values of one fixed optimization problem.

![Forward service and economic outcomes at strength 20](comparison.png)

![Original-denominator service by flow at sensitivity 3 and strength 20](flow-service.png)

![Initial smallest-size ask offsets](quotes.png)

At sensitivity zero, raw and quality controls coincide. At zero strength, all three numerical policies recover the cost-aware risk-only control. A common positive weight other than one rescales effective penalty strength, as verified independently in the model tests.

## Paired uncertainty and estimands

The table shows quality minus raw common-quality objective using within-path differences. Student 95% intervals use independent paths, and all cases reuse seeds. These are marginal intervals across dependent metrics and cases, without a multiple-comparison guarantee.

| Quality sensitivity | Strength | Paired common-objective mean | Approximate 95% interval |
| --- | --- | --- | --- |
| 0 | 0 | 0.000000 | [0.000000, 0.000000] |
| 0 | 5 | 0.000000 | [0.000000, 0.000000] |
| 0 | 20 | 0.000000 | [0.000000, 0.000000] |
| 1 | 0 | 0.000000 | [0.000000, 0.000000] |
| 1 | 5 | 0.271182 | [-0.006876, 0.549240] |
| 1 | 20 | 0.426059 | [-0.486820, 1.338939] |
| 3 | 0 | 0.000000 | [0.000000, 0.000000] |
| 3 | 5 | 0.151967 | [-0.356631, 0.660565] |
| 3 | 20 | 1.151796 | [0.053481, 2.250112] |

At sensitivity 3/strength 20, paired net PnL has mean 1.501296 and interval [0.387152, 2.615439]. Paired common objective has mean 1.151796 and interval [0.053481, 2.250112]. Several other cases include zero. The positive marginal interval in the selected case is not evidence of a uniform or matched-service advantage.

The initial 32 seeds were a variance pilot. Its common-objective standard error was 0.7033, suggesting a 128-path half-width around 0.70. The observed final half-width is about 1.10, illustrating the pilot's limited precision. The budget remains fixed; no extra paths or cases were selected to obtain significance.

Expected time-average service, realized raw filled/requested ratios, and realized quality-weighted ratios are saved separately. In the displayed case, mean realized quality ratios are 3.5270% for risk-only, 16.9261% for raw targeting, and 12.0351% for quality targeting. Their expected quality service levels are 6.1984%, 18.6233%, and 15.2813%. A random denominator inside each realized path ratio explains why these are different estimands. All 128 realized denominators are defined in this case; zero-denominator handling is tested and undefined counts are exported in every case.

![Forward expectations and replay mean intervals](validation.png)

## Numerical evidence

| Quality sensitivity | Strength | Maximum initial quote change, 240 to 480 | Quote change, 480 to 960 | Maximum aligned value change, 240 to 480 | Value change, 480 to 960 |
| --- | --- | --- | --- | --- | --- |
| 0 | 0 | 0.000401 | 0.000200 | 0.000744 | 0.000372 |
| 0 | 5 | 0.000453 | 0.000226 | 0.001364 | 0.000682 |
| 0 | 20 | 0.000564 | 0.000281 | 0.002141 | 0.001070 |
| 1 | 0 | 0.000401 | 0.000200 | 0.000744 | 0.000372 |
| 1 | 5 | 0.000472 | 0.000236 | 0.001235 | 0.000617 |
| 1 | 20 | 0.000439 | 0.000219 | 0.001884 | 0.000941 |
| 3 | 0 | 0.000401 | 0.000200 | 0.000744 | 0.000372 |
| 3 | 5 | 0.000477 | 0.000238 | 0.001141 | 0.000570 |
| 3 | 20 | 0.000438 | 0.000219 | 0.001630 | 0.000815 |

Quotes use currency per asset unit and values use currency. Both adjacent refinement changes approximately halve. The maximum recorded dual residual is 9.9832e-12 and the maximum forward mass error is 8.89e-16. Primary numerical construction values differ from forward quality-policy objectives by 0.001215 to 0.002414 currency. Refinement differences are evidence on the chosen inventory lattice, not certified error bounds for other domains or request distributions. The largest size equals the inventory cap, creating statewise capacity changes near inventory zero.

## Saved files

| File | Contents |
| --- | --- |
| `config.json`, `study.json` | Effective scenario, units, known costs, targets, sensitivities, strengths, grid and replay budget |
| `summary.json` | Construction/evaluation targets, cost information, common forward/replay metrics, flow accounting, intervals, undefined-ratio counts, refinement, residuals, environment and source fingerprint |
| `samples.csv` | All 3456 paired path/policy rows, expected service, realized ratios and per-flow cash/volume denominators |
| `quotes.csv` | Initial smallest-size bid/ask offsets, actual costs, scoring weights, applied dual subsidies and both statewise service measures |
| `comparison.png`, `flow-service.png` | Cross-sensitivity forward outcomes and selected flow service |
| `quotes.png`, `validation.png` | Selected quote curves and forward-versus-replay mean intervals |
| `timings.json` | Separate single observed durations |

Nine generated files other than `timings.json` reproduce byte for byte in the locked environment, including from the built wheel outside the checkout with explicit configuration and study paths. Timings are not repeated performance benchmarks.
