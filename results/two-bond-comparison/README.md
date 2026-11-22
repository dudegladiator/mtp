# Synthetic two-bond correlation experiment

```bash
uv run --locked python -m mtp.cli.compare_two_asset
```

See [the model, derivation, numerical contract, and scope](../../docs/two-bond-benchmark.md).

| Correlation | Maximum quote error | Uniform quote RMSE | Maximum value error |
| --- | --- | --- | --- |
| -0.5 | 0.168046 | 0.039398 | 0.441814 |
| 0 | 0.133812 | 0.038545 | 0.357622 |
| 0.5 | 0.168046 | 0.039398 | 0.441814 |

Quote errors use currency per asset unit; values use currency. Errors include all primary time/inventory points and all admissible configured marks with equal weight. They are not probability-weighted errors or achieved trading outcomes.

At zero correlation, maximum value additivity error is approximately 8.88e-16 currency. The first bond's quotes are independent of the second inventory. Positive correlation makes a long position in the other bond widen bids; negative correlation reverses that effect. The two nonzero-correlation cases mirror each other.

Reference refinement from 80 to 160 to 320 steps halves initial quote changes: approximately 0.001451 to 0.000727 in the correlated cases, versus approximation maximum error 0.168046. The largest error is associated with the second bond near a capacity transition. Refinement differences provide convergence evidence, not rigorous error bounds.

| Saved solve measurement | Numerical reference median (seconds) | Quadratic median (seconds) |
| --- | --- | --- |
| Correlation -0.5 | 0.115451 | 0.003791 |
| Correlation 0 | 0.121720 | 0.002904 |
| Correlation 0.5 | 0.125448 | 0.004057 |

Each solver has an initial same-grid solve before 3 timing repetitions. Timings exclude refinement, rendering, and startup. The saved platform, source fingerprint, and min/max durations are in `timings.json`. These are observed solve costs, not universal or per-quote speed guarantees.

| File | Contents |
| --- | --- |
| `config.json` | Effective input configuration, correlation cases, units, and refinement budget |
| `summary.json` | Errors, worst quote, grid, solver settings/residuals, refinement, source comparison, and provenance |
| `quotes.csv` | Initial bid/ask slices for both assets, sizes, flows, and varying inventory coordinate |
| `values.npz` | Initial numerical/quadratic value grids and complete coefficient/time arrays |
| `comparison.png` | Four initial bid slices corresponding to the axes in BEGV Figures 8 to 11 |
| `surfaces.png` | Value and bond-1 bid surfaces, shared comparison scales, and masked blocked bids |
| `correlation.png` | Cross-inventory bid effects at zero own inventory |
| `source-comparison.csv` | Selected source observations and calculated errors, empty in the synthetic run |
| `timings.json` | Intentionally variable solve timings and array storage sizes |

The eight outputs other than `timings.json` are deterministic in the locked environment. Array storage counts exclude other process memory. Multi-asset replay, achieved PnL, and large-portfolio performance are outside this benchmark.

![Initial bid comparison](comparison.png)

![Value and quote surfaces](surfaces.png)

![Cross-inventory effects](correlation.png)
