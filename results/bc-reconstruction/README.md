# Conditional BC2026 reconstruction

```bash
uv run --locked python -m mtp.cli.reconstruct_raw_target
```

This reconstructs selected Figures 1 to 5 under explicit assumptions. The [method](../../docs/raw-target-studies.md), [source audit](../../docs/source-audit.md), and [digitization provenance](../../data/bc-2026/README.md) explain the scope. The paper's numerical volatility and full normalization/discretization/stationarity conventions remain unconfirmed. We assume volatility 1, basis-point price offsets, million-notional inventory, step 1, and 3000 explicit-Euler steps/day. These were declared independently of the graphical observations.

## Graphical comparison

All 28 selected observations agree within three-pixel graphical uncertainty. This is a conditional graphical match, not recovery of the missing source inputs. The comparison uses the numerical curve labelled exact in the source, rather than claiming exact numerical ordinate data.

| Metric | Points | Maximum absolute error | Graphical tolerance |
| --- | --- | --- | --- |
| Size-1 ask offset | 6 | 0.009311 basis point | 0.049587 basis point |
| Instantaneous service | 6 | 0.000737 | 0.001974 |
| Applied dual | 6 | 0.005088 basis point | 0.011765 basis point |
| Expected service | 5 | 0.000110 | 0.000240 |
| Penalized objective | 5 | 0.080407 normalized cash | 0.238727 normalized cash |

![Selected source curves and reconstructed controls](reconstruction.png)

## Strength and horizon diagnostics

Quotes are frozen at time zero of the final one-day solve and executed for one day. Net PnL, risk costs, and service penalties are all included in the objective. The objective definition changes with strength; it is common between the numerical and quadratic policies within a case.

| Strength | Numerical expected service | Numerical penalized objective | Largest initial quote change, solve horizon 0.5 to 1 day |
| --- | --- | --- | --- |
| 0.1 | 7.0241% | 259.910538 | 6.76e-08 |
| 1 | 7.2320% | 257.654461 | 6.37e-08 |
| 10 | 8.4323% | 245.476623 | 9.98e-08 |
| 100 | 9.7250% | 232.944827 | 2.72e-06 |
| 1000 | 9.9705% | 230.523080 | 2.33e-05 |

All final horizon changes are below the chosen 1e-4 quote tolerance over every admissible quote on the full inventory lattice. This is measured convergence, not proof of an infinite-horizon optimum. Frozen-policy forward probability mass errors are below 3e-13 and minimum probabilities are nonnegative in this run. Forward propagation uses a sparse augmented matrix exponential and does not clip probabilities.

At strength 10, 3000-to-6000-step refinement changes initial quotes by 3.86e-13 basis point and service by 5.54e-15. The largest aligned value-table change remains 0.152268 normalized cash, including levels near the terminal region. Initial quote convergence does not imply uniform value-table accuracy. Time refinement at other strengths and spatial error bounds are outside this study.

Changing assumed volatility from 1 to 0.5 or 2 changes full-lattice initial quotes by as much as 4.4354 or 9.4015 basis points, respectively, and service by 0.1313 or 0.1503. The missing source volatility materially affects the result.

![Quote-strength sensitivity and expected service/objective](penalty.png)

The quadratic proxy uses nonlinear dual execution and actual boundary admissibility. It need not dominate or be dominated by a frozen finite-horizon numerical policy, since neither frozen execution is optimized as a separate infinite-horizon problem. Only the implemented proxy is compared; the paper's other approximation variants are not reproduced. Figure 4 is a qualitative curve reconstruction; the quantitative reference observations cover Figures 1 to 3 and 5 only.

## Files

| File | Contents |
| --- | --- |
| `config.json`, `study.json` | Effective units, source-based parameters, chosen assumptions and diagnostics |
| `summary.json` | Source/extraction manifest, assumptions, fingerprint, forward expectations, convergence, refinement and volatility sensitivity |
| `quotes.csv` | All initial size-1 quotes, service and duals across strengths, inventories and both methods |
| `source-comparison.csv` | Every graphical observation, calculated value, signed error and tolerance verdict |
| `reconstruction.png`, `penalty.png` | Selected curve comparisons and penalty sensitivity |
| `timings.json` | Separate single-run durations |

Seven generated files other than `timings.json` are deterministic in the locked environment. See [verification](../../docs/reviews/raw-target-studies.md).
