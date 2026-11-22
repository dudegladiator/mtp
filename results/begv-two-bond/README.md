# BEGV Section 6 two-bond reconstruction

```bash
uv run --locked python -m mtp.cli.compare_two_asset --config configs/begv-two-bond.json --output-dir results/begv-two-bond
```

See [the model, derivation, numerical contract, and scope](../../docs/two-bond-benchmark.md).

| Correlation | Maximum quote error | Uniform quote RMSE | Maximum value error |
| --- | --- | --- | --- |
| 0.5 | 0.291909 | 0.044617 | 34278.354547 |

Quote errors use euro per asset; values use euro. Errors include all primary time/inventory points and all admissible configured marks with equal weight. They are not probability-weighted errors or achieved trading outcomes.

All **24 selected graphical observations** agree within their declared extraction uncertainty. They represent 20 unique policy/inventory queries because zero inventory appears in two figures per bond. The largest discrepancy is 0.00003197 euros per asset.

| Source figure | Numerical-reference marker max error | Quadratic marker max error |
| --- | --- | --- |
| 8 | 0.00000781 | 0.00000550 |
| 9 | 0.00000648 | 0.00000324 |
| 10 | 0.00000749 | 0.00000604 |
| 11 | 0.00003197 | 0.00001737 |

Each implementation is compared with its own marker type, numerical circles or approximation circles, at size 12500. [The extraction manifest](../../data/begv-2021/README.md) pins PDF/CSV checksums, source settings, calibration, drawing indices, and uncertainty. This is a selected graphical reconstruction, not a reproduction of all figure ordinates or the 4000-path PnL histograms.

The complete source-grid worst approximation quote is a bond-2 size-6250 bid from inventory (75000, 293750) at time zero, with error about 0.291909 euros per asset. Approximation error can be large near capacity even though each policy agrees with its own source markers. The polynomial derivation omits boundary indicators.

The published grid has 101 time points and 25 by 97 inventory states. It is refined to 201 and 401 time points on the same inventory lattice. Initial quotes change by approximately 2.24e-9 and 5.35e-10 euros per asset. Complete value-table changes remain approximately 1300.55 and 669.14 euros, so mature initial quote stability does not establish convergence of every transient value. No spatial refinement bound is claimed.

| Saved solve measurement | Numerical reference median (seconds) | Quadratic median (seconds) |
| --- | --- | --- |
| Correlation 0.5 | 6.131671 | 0.015550 |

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
