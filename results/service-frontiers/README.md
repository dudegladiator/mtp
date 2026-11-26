# Matched attained-quality service study

The complete result pack was regenerated in the locked Python 3.12 environment during the final review. All nine deterministic exports match a complete installed-wheel run byte for byte; timings are recorded separately. Independent checks reconcile every path, paired confidence interval and pilot-selected budget. See [verification](../../docs/reviews/service-frontiers.md).

```bash
uv run --locked python -m mtp.cli.compare_frontiers
```

The [method](../../docs/service-frontiers.md) specifies the target families, fixed reference weights, overlapping ranges, first-crossing search, pilot budgets and robustness matrix. Calibration uses the actual synthetic market as an offline comparison benchmark, including for cost-error cases. These are declared target-family comparisons, not source-table reproductions or globally optimal constrained frontiers.

## Verified complete study

The source experiment completed eight case/strength combinations and twelve matched raw/quality pairs. All requested matches were inside their sampled overlaps. It generated 262 sweep/search target evaluations and 7,404 path/policy rows, representing 384 pilot pairs and 3,318 final validation pairs. The same seed streams are reused across comparisons.

Differences below are quality minus raw economic value (net PnL minus inventory risk), without any evaluation service penalty.

| Case | Strength | Matched service | Forward economic difference | Final paired mean | Marginal 95% interval | Final paths |
| --- | --- | --- | --- | --- | --- | --- |
| Baseline | 5 | 10% | 0.097322 | 0.110133 | [-0.301916, 0.522182] | 249 |
| Baseline | 5 | 15% | 0.486348 | 0.506532 | [0.076958, 0.936106] | 295 |
| Baseline | 5 | 20% | 1.174075 | 1.126404 | [0.671315, 1.581493] | 434 |
| Baseline | 20 | 10% | 0.098463 | -0.034225 | [-0.425796, 0.357345] | 239 |
| Baseline | 20 | 15% | 0.487376 | 0.491079 | [0.056637, 0.925521] | 291 |
| Baseline | 20 | 20% | 1.173454 | 1.218217 | [0.757484, 1.678951] | 417 |
| Equal costs | 20 | 15% | 0.000000 | 0.000000 | [0.000000, 0.000000] | 128 |
| Small cost gap | 20 | 15% | 0.213973 | 0.010287 | [-0.540440, 0.561015] | 128 |
| Higher volatility | 20 | 15% | 0.532122 | 0.608686 | [0.074539, 1.142833] | 373 |
| Smaller requests | 20 | 15% | 0.372069 | 0.162583 | [-0.047465, 0.372632] | 128 |
| Underestimated cost | 20 | 15% | 1.175621 | 0.750268 | [0.376042, 1.124494] | 184 |
| Overestimated cost | 20 | 15% | 0.043487 | -0.023589 | [-0.355283, 0.308105] | 452 |

At strength 20 and 15% requested quality service, raw attained 14.997937% and quality attained 15.000087%. Their preferred targets were 0.158516 and 0.196133 respectively. Expected net PnL was 0.829350 versus 1.262481; economic value was 0.447051 versus 0.934427. Actual flow costs fell from 1.373881 to 0.548723 currency, and inventory exposure fell from 25.486581 to 21.870242 squared asset units times day. Raw service fell from 11.302373% to 9.427792%, while low-cost flow service rose from 15.735341% to 16.111969% and high-cost flow service fell from 6.869405% to 2.743614%.

The paired net PnL interval [-0.017121, 0.830179] includes zero. Several economic intervals also include zero. The underestimation forward economic difference is slightly above its saved marginal interval. Overestimation largely removes the expected benefit and has expected net PnL difference -0.000691. These outcomes were retained without increasing final sample counts.

Pilot seeds were 42026 to 42057, with disjoint final seeds starting at 42058. Final budgets ranged from 128 to 452; no 1024-path cap bound. Observed interval half-widths reached 0.591551 currency despite a pilot projection target of 0.5. Reference weights change across actual-cost cases but remain fixed within each comparison. Matching expected quality service does not match inventory exposure or statewise service dispersion.

![Baseline target-family curves](frontiers.png)

![Matched baseline economics and flow allocation](matched-outcomes.png)

![Robustness, forward differences and final paired intervals](robustness.png)

![Matching, fixed-target refinement and statistical precision](accuracy.png)

## Preserved exports

| File | Contents |
| --- | --- |
| `config.json`, `study.json` | Effective scenario and full experiment protocol |
| `curves.csv` | All sampled/search target evaluations, economics, both service measures and cost/weight information |
| `samples.csv` | All pilot and final path-policy rows, seeds, service measures and per-flow accounting |
| `summary.json` | Calibrated targets, complete forward and paired summaries, budgets and numerical checks |
| `timings.json` | Separate single-run case timings |
| Four PNG files | Target families, matched outcomes, robustness and numerical/statistical diagnostics |

The seven previously preserved input/data/figure files reproduce their committed bytes. The restored `samples.csv`, `summary.json` and `timings.json` complete the pack. `tests/test_frontier_results.py` independently checks saved path accounting, final seed pairs and Student confidence intervals, and fails if the required evidence is absent.
