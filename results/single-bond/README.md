# Single-bond RFQ replay

Regenerate from the repository root:

```bash
uv run --locked python -m mtp.cli.simulate
```

This is one independently specified synthetic path with seed 2026, using [the declared configuration](../../configs/single-bond.json). It contains 146 RFQ opportunities and 430 requested asset units over one day. Both policies use the same requests, reference prices, and execution draws.

| Result | Fixed spread | Static quote |
| --- | --- | --- |
| Filled requests | 7 | 6 |
| Filled asset units | 23 | 18 |
| Size-weighted hit ratio | 5.3488% | 4.1860% |
| Final inventory | 1 | -4 |
| Spread revenue | 11.500000 | 12.331940 |
| Flow cost | 0.220000 | 0.220000 |
| Inventory price PnL | -4.876987 | -3.750948 |
| Terminal charge | 0.010000 | 0.040000 |
| Net PnL | 6.393013 | 8.320992 |

PnL and costs use generic currency units. The largest absolute reconciliation error is below $3\times10^{-12}$. These single-path results illustrate execution and accounting. Statistical policy ranking and source-paper numerical reproduction remain later research work.

| File | Contents |
| --- | --- |
| `config.json` | Full effective configuration, including defaults and the actual seed |
| `tape.csv` | Shared opportunities and execution draws, plus initial and terminal price records |
| `fixed-spread.csv` | Complete fixed-policy ledger, with quotes, outcomes, balances, and cumulative PnL components |
| `static-quote.csv` | The corresponding static-policy ledger on the same tape |
| `summary.json` | Overall and flow-level metrics, versions, source fingerprint, and tape checksum |
| `simulation.png` | Reference/quote prices, inventory, cash, and net marked PnL |

The CSV ledgers keep inventory-blocked and unfilled requests. Blocked requests have blank quotes and zero effective fill probability. The terminal charge is shown separately, with trading cash and remaining inventory retained. See [the model and reconciliation notes](../../docs/rfq-simulation.md) for exact conventions.

![Single-bond policy replay](simulation.png)
