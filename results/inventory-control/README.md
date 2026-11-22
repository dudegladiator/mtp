# Inventory-aware RFQ control

Regenerate from the repository root:

```bash
uv run --locked python -m mtp.cli.solve_inventory
```

This independently specified synthetic scenario uses seed 2026, 146 opportunities, and 430 requested asset units. Both flow costs are zero. The fixed, static, and inventory-aware policies share every request, price increment, and execution draw. See [the derivation and conventions](../../docs/inventory-control.md).

| Metric | Fixed spread | Static quote | Inventory control |
| --- | --- | --- | --- |
| Filled requests | 7 | 6 | 4 |
| Filled asset units | 23 | 18 | 16 |
| Net PnL | 6.613013 | 8.540992 | 8.076137 |
| Integrated squared inventory | 18.907909 | 13.085415 | 9.840061 |
| Inventory risk cost | 0.945395 | 0.654271 | 0.492003 |
| Penalized payoff | 5.667617 | 7.886721 | 7.584134 |
| Final inventory | 1 | -4 | -4 |

The control path has 24.8% less inventory exposure than the static path and a lower penalized payoff. These are illustrative path outcomes. They do not rank expected policy performance. The largest absolute PnL reconciliation error is below $2\times10^{-12}$.

| Time steps | `dt * total_rate` | Initial value correction | Max aligned value change | Max initial quote change |
| --- | --- | --- | --- | --- |
| 600 | 0.25 | 28.832630 | n/a | n/a |
| 1200 | 0.125 | 28.830571 | 0.012704 | 0.000273 |
| 2400 | 0.0625 | 28.829543 | 0.006346 | 0.000137 |

Changes are against the preceding, coarser solve. Value changes cover every aligned time and inventory. Quote changes cover every admissible size, side, and flow at time zero. Their approximately halving differences support first-order time convergence. The saved 600-step value table is a numerical approximation.

| File | Contents |
| --- | --- |
| `config.json`, `control.json` | Effective scenario and solver input settings |
| `summary.json` | Policy metrics, full derived control settings, refinement, source fingerprint, tape checksum, and versions |
| `tape.csv` | Shared initial/terminal prices, requests, and execution uniforms |
| `fixed-spread.csv`, `static-quote.csv`, `inventory-control.csv` | Complete accounting and quote ledgers |
| `values.npz` | Float64 arrays `times` (601), `inventories` (81), and `values` (601 by 81) |
| `quotes.csv` | Bid/ask offsets for every inventory, size, and flow at times 0, 0.25, 0.5, 0.75, and 1; inadmissible offsets are blank |
| `control.png` | Value heatmap and initial quote curves, including negative inventory-reducing offsets |
| `simulation.png` | Shared-path quote, inventory, cash, and net PnL comparison |

![Value correction and inventory-dependent quotes](control.png)

![Three-policy replay](simulation.png)

This pack implements a Model B reduction with logistic RFQs. It does not reproduce G2017's exponential-intensity figures. Source-paper figure matching, forward-law/Monte Carlo agreement, and statistical comparisons remain pending.
