# Synthetic raw hit-ratio comparison

```bash
uv run --locked python -m mtp.cli.compare_hit_ratio
```

This implements BC2026's raw size-weighted hit-ratio mechanism in an explicitly synthetic single-bond scenario. It does not reproduce the paper's numerical figures. See [the mathematical contract and source limitations](../../docs/hit-ratio-targeting.md) and [verification record](../../docs/reviews/hit-ratio-targeting.md).

The scenario has a one-day horizon, sizes 1/5/20, per-side rates 5/2/0.5, volatility 1, inventory cap 20, zero drift/costs/terminal charge, and risk aversion 0.03. Total opportunity volume is 50 asset units/day. The study uses 240 reference steps, 480- and 960-step refinements, and 128 shared replay seeds per case.

## Service and cash trade-off

These are forward expectations. Service is expected time-average instantaneous service, which here equals expected filled volume divided by original expected requested volume. Cash PnL and objective use generic currency units. Every policy in a row is charged the same inventory risk and service-target penalty.

| Preferred target | Strength | Policy | Expected service | Expected cash PnL | Expected common objective |
| --- | --- | --- | --- | --- | --- |
| 10% | 0 | Numerical risk-only / numerical target | 6.353% | 3.305630 | 3.036997 |
| 10% | 0 | Quadratic target | 6.805% | 3.249430 | 2.978525 |
| 10% | 5 | Numerical risk-only | 6.353% | 3.305630 | 2.864788 |
| 10% | 5 | Numerical target | 7.282% | 3.299765 | 2.907645 |
| 10% | 5 | Quadratic target | 7.671% | 3.205669 | 2.841241 |
| 10% | 20 | Numerical risk-only | 6.353% | 3.305630 | 2.348160 |
| 10% | 20 | Numerical target | 8.533% | 3.191731 | 2.750519 |
| 10% | 20 | Quadratic target | 8.770% | 3.075276 | 2.680452 |
| 30% | 0 | Numerical risk-only / numerical target | 6.353% | 3.305630 | 3.036997 |
| 30% | 0 | Quadratic target | 6.805% | 3.249430 | 2.978525 |
| 30% | 5 | Numerical risk-only | 6.353% | 3.305630 | -3.958789 |
| 30% | 5 | Numerical target | 14.030% | 1.759492 | -1.872062 |
| 30% | 5 | Quadratic target | 14.641% | 1.362323 | -2.018339 |
| 30% | 20 | Numerical risk-only | 6.353% | 3.305630 | -24.946148 |
| 30% | 20 | Numerical target | 23.091% | -3.127189 | -6.074179 |
| 30% | 20 | Quadratic target | 23.351% | -3.442903 | -6.203015 |

At a preferred target of 30% and strength 20, numerical target control raises expected service from 6.35% to 23.09%, while expected cash PnL falls from +3.31 to -3.13. It improves the common penalized objective by 18.87 because it substantially reduces the service penalty. This is a service/profit trade-off, not a profit improvement. The penalty is soft and two-sided; finite strength does not require exact target attainment. Statewise capacity is at least 50% here, so the remaining gap to 30% cannot simply be attributed to infeasibility.

The quadratic policy is close in expected service but can differ materially at individual inventory states. Its value proxy excludes boundary effects, while its executed nonlinear dual respects the actual inventory constraints. The largest size equals the inventory cap: moving one unit away from zero blocks one direction of that size. These capacity changes produce visible quote kinks.

![Service, PnL, objective, and exposure trade-offs](tradeoffs.png)

## Replay uncertainty and estimands

| Preferred target | Strength | Paired numerical-target minus baseline objective | Approximate 95% mean interval |
| --- | --- | --- | --- |
| 10% | 0 | 0 | [0, 0] |
| 10% | 5 | 0.095261 | [-0.422846, 0.613368] |
| 10% | 20 | 0.571346 | [-0.536160, 1.678852] |
| 30% | 0 | 0 | [0, 0] |
| 30% | 5 | 3.096297 | [1.593264, 4.599330] |
| 30% | 20 | 19.636930 | [17.761191, 21.512669] |

Intervals use Student quantiles over 128 paired independent paths within each case. Cases reuse seeds and are not independent experiments. These are marginal finite-budget intervals, not simultaneous guarantees. The weaker 10% cases do not establish a positive objective difference at this sample budget.

In the displayed 30%/20 case, mean realized filled/requested path ratios are 5.379% for the baseline, 25.865% for numerical target control, and 26.699% for quadratic target control. All 128 requested-volume denominators are nonzero in this run. These mean path ratios differ from expected time-average service because a random denominator is inside each path ratio. The output records undefined ratios separately and never replaces them with zero.

![Forward expectations and replay mean intervals](validation.png)

![One common-random-number RFQ replay](simulation.png)

The replay figure is the first shared tape for the displayed case, not an average outcome. Service and inventory-risk costs enter the reported objective without changing the cash ledger.

## Numerical checks

| Preferred target | Strength | Maximum initial quote change, 240 to 480 steps | Maximum value change | Quadratic quote RMSE | Maximum quadratic quote error |
| --- | --- | --- | --- | --- | --- |
| 10% | 0 | 0.000504 | 0.001029 | 0.066340 | 0.630643 |
| 10% | 5 | 0.000468 | 0.001219 | 0.065506 | 0.589334 |
| 10% | 20 | 0.000427 | 0.001468 | 0.064341 | 0.513985 |
| 30% | 0 | 0.000504 | 0.001029 | 0.066340 | 0.630643 |
| 30% | 5 | 0.000485 | 0.002038 | 0.072303 | 0.482281 |
| 30% | 20 | 0.000514 | 0.002860 | 0.072933 | 0.353665 |

Quote units are currency per asset unit; values use currency. Approximation errors weight all primary time/inventory points and admissible marks equally, not by their trading probability. The full-grid maximum quadratic value error ranges from 1.17 to 2.04 currency. Refinement differences are convergence evidence, not rigorous error bounds.

The next refinement, from 480 to 960 steps, reduces the maximum initial quote change across cases to 0.000257 currency per asset and the maximum value change to 0.001429 currency. Value, initial quote, and initial service changes approximately halve in every case, supporting first-order time convergence on this lattice. Both adjacent-level comparisons are recorded in `summary.json`; no spatial error bound is claimed.

The maximum dimensionless dual residual is 9.9993e-12. At initial inventory zero, numerical construction values exceed forward-evaluated policy objectives by 0.00164 to 0.00257 currency at the primary time step. The construction-value panel compares only the target numerical value and target quadratic proxy. Achieved objectives for all three policies are evaluated under the common target separately.

![Target values, quotes, applied duals, and instantaneous service](comparison.png)

## Saved files

| File | Contents |
| --- | --- |
| `config.json`, `study.json` | Effective scenario, units, targets, strengths, grid, and replay budget |
| `summary.json` | Forward results, Monte Carlo intervals, paired differences, refinement, approximation errors, residuals, solvers, environment, and source fingerprint |
| `samples.csv` | Path-level metrics for all cases and policies |
| `quotes.csv` | Initial and near-terminal quotes, duals, and service for all inventory states and configured marks |
| `controls.npz` | Sampled value tables, full coefficient/closure time series, and initial dual/service arrays |
| `comparison.png`, `tradeoffs.png` | Statewise control and cross-case economic comparisons |
| `simulation.png`, `validation.png` | One shared replay and forward-versus-Monte-Carlo checks |
| `timings.json` | Separate observed computation durations |

All ten generated files other than `timings.json` are byte-reproducible in the locked environment, including when running the built wheel outside the source checkout with the same explicit input files. Timings are single observed durations, not repeated performance benchmarks. BC2026 source-figure reconstruction still needs the missing volatility, normalization, discretization, and stationary-policy inputs.
