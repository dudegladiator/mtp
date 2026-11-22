# Single-bond quadratic approximation study

Regenerate from the repository root:

```bash
uv run --locked python -m mtp.cli.compare_approximation
```

This is an independently specified BEGV Model B adaptation, using zero terminal cost and identical execution limits for both policies. Each case has 256 shared-tape seeds, 2026 through 2281. See [the derivation and numerical contract](../../docs/quadratic-approximation.md).

| Case | Max quote error | Occupied quote RMSE | Reference expected objective | Quadratic expected objective | Reference minus quadratic |
| --- | --- | --- | --- | --- | --- |
| baseline | 0.702347 | 0.051709 | 28.931603 | 28.886481 | 0.045122 |
| tight capacity | 0.920352 | 0.503462 | 23.852331 | 22.724352 | 1.127979 |
| short horizon | 0.647282 | 0.039488 | 3.521353 | 3.520471 | 0.000882 |
| positive drift | 0.719694 | 0.052769 | 29.023815 | 28.976843 | 0.046972 |

Quote errors use currency per asset unit; objectives use currency. The baseline expected-objective gap is about 0.16%, while the tighter-cap gap is about 4.73%. The proxy ignores capacity indicators, while actual execution uses the same caps for both policies. These are synthetic results and do not establish universal accuracy.

The baseline maximum error occurs in a one-unit ask at inventory -20 around time 0.84833. In the tight-cap case, it occurs in a one-unit bid at inventory zero around time 0.69375. With cap 20, a one-unit bid moves the dealer from admitting both twenty-unit sides to blocking the twenty-unit bid. Capacity effects can therefore influence small quotes at central inventories. The experiment does not separately attribute every error to boundary omission versus the Hamiltonian expansion.

| Paired quadratic minus reference objective | Mean | Approximate 95% mean interval |
| --- | --- | --- |
| baseline | 0.089569 | [-0.604930, 0.784067] |
| tight capacity | -2.243497 | [-3.525981, -0.961013] |
| short horizon | -0.007623 | [-0.015983, 0.000738] |
| positive drift | -0.300363 | [-0.813905, 0.213179] |

Intervals use within-seed differences and sample variance. They are marginal Student intervals for this declared simulation budget. The tight-cap interval excludes zero; the other reported objective-difference intervals include zero.

The baseline numerical initial value is 28.932662 and the proxy value is 29.497170. The evaluated quadratic policy objective is 28.886481. The proxy value must not be reported as an achieved policy payoff. Numerical reference refinement from 1200 to 2400 steps changes initial quotes by about 0.000139 in the baseline.

| Saved baseline measurement | Numerical reference | Quadratic approximation |
| --- | --- | --- |
| Median solve time (seconds) | 0.493127 | 0.002156 |
| Median 128-query batch (seconds) | 0.004428 | 0.004408 |
| Stored value/coefficient array bytes | 1555848 | 57624 |

Timing uses one warm-up and seven repetitions on the recorded platform. These observed durations are not performance guarantees. The coefficient solve and per-quote batch are measured separately. Stored arrays have 81 inventory values versus three coefficients at each of 2401 time points; array bytes are not process memory. The full query list, measurement range, source fingerprint, and machine information are in `timings.json`.

| File | Contents |
| --- | --- |
| `config.json`, `study.json` | Base scenario and explicit four-case experiment settings |
| `summary.json` | Effective per-case configurations, solver settings, errors/regions/worst query, reference refinement, expected outcomes, mean intervals, paired differences, and provenance |
| `quotes.csv` | Every admissible side/size/flow at time zero and 95% of each horizon, with both offsets and signed error |
| `samples.csv` | Every case/seed/policy replay result |
| `curves.npz` | Per-case time/inventory grids, sampled reference/proxy values, and coefficients at up to 25 times |
| `comparison.png` | Baseline initial value and size-1 bid/ask curves |
| `accuracy.png` | Baseline quote-error heatmap and case-wise maximum/occupied RMSE |
| `simulation.png` | One baseline shared-tape price, quote, inventory, cash, and PnL replay |
| `timings.json` | Intentionally variable duration measurements and their protocol |

The nine research outputs are deterministic in the locked environment. `timings.json` changes when measurements are repeated. The [two-bond benchmark](../begv-two-bond/README.md) compares selected source approximation markers separately.

![Value and quote comparison](comparison.png)

![Accuracy across inventory, time, and regimes](accuracy.png)

![Baseline paired replay](simulation.png)
