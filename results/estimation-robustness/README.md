# Estimation robustness frontier

This additional synthetic study fixes the true high-flow cost at 0.8 currency per filled asset unit and sweeps the high-flow cost supplied to both raw and quality-target policy construction. The two policy families are matched at 15% attained expected quality service under fixed actual-cost reference weights, with strength 20.

It is not a source-paper reproduction, empirical calibration, online learning model, confidence interval, or new robust controller. See the [method and break-even definition](../../docs/estimation-robustness.md).

```bash
uv run --locked python -m mtp.cli.compare_estimation_robustness
```

## Main result

Differences are quality minus raw deterministic forward expectations. Economic value is net PnL minus inventory risk.

| Supplied high-flow cost | Estimation error | Net PnL difference | Economic difference | Raw high-flow service | Quality high-flow service |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 0.0 | -0.8 | 0.000000 | 0.000000 | 14.9984% | 14.9984% |
| 0.4 | -0.4 | 1.123488 | 1.175621 | 10.3449% | 5.3220% |
| 0.8 | 0.0 | 0.433131 | 0.487376 | 6.8694% | 2.7436% |
| 1.2 | 0.4 | -0.000691 | 0.043487 | 4.4569% | 1.6383% |
| 1.6 | 0.8 | -0.189812 | -0.156910 | 2.8567% | 1.0273% |
| 2.0 | 1.2 | -0.243457 | -0.220095 | 1.8211% | 0.6561% |

At the correct estimate, quality targeting improves expected economic value by 0.487376 currency while reducing high-flow service. The benefit is nearly removed at a supplied cost of 1.2 and is negative at 1.6 and 2.0.

The sampled benefit-loss bracket is [1.2, 1.6]. Linear interpolation places a descriptive crossing at supplied high-flow cost 1.286801, an overestimation of 0.486801 relative to the true cost. This interpolation is not an exact solved threshold or evidence of statistical significance.

The exact zero at supplied cost 0 is a separate structural reduction: estimated costs are equal, quality weights become equal, and the raw and quality policies coincide. It should not be presented as the practical overestimation threshold.

All six pairs matched within 0.0001 service per policy. The largest raw/quality pair mismatch was 0.0000945, or about 0.00945 percentage points.

![Estimation robustness and costly-flow allocation](estimation-robustness.png)

## Preserved exports

| File | Contents |
| --- | --- |
| `config.json`, `study.json` | Effective scenario and declared estimation grid |
| `summary.json` | Complete matched policies, forward outcomes, weights, calibrations and break-even records |
| `sweep.csv` | Flattened economics, service allocation and matching error for all six estimates |
| `estimation-robustness.png` | Forward economics and high-flow service against estimation error |
| `timings.json` | Separate observed duration for each estimate |

The sweep uses deterministic forward expectations. Statistical replay uncertainty and estimation-data uncertainty are outside this result pack.
