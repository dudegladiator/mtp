# RFQ simulation and accounting

The simulator replays policy-independent opportunities through quote policies. Its first scenario is an independently specified synthetic example. It supplies the event engine and accounting needed for later paper reproductions, dynamic control, and the final interactive demonstration.

## Run and inspect

From the repository root:

```bash
uv sync --locked
uv run --locked python -m mtp.cli.simulate
```

Use a different seed and output directory:

```bash
uv run --locked python -m mtp.cli.simulate --config configs/single-bond.json --seed 42 --output-dir /tmp/mtp-rfq-example
```

The output contains a complete configuration, the common tape, two policy ledgers, a summary, and a four-panel plot. Files are described in the [saved example](../results/single-bond/README.md). The command computes and renders the results before writing output files, so invalid scenarios leave existing exports intact. Operating-system write failures can still interrupt file delivery.

## Declared scenario and units

| Input | Default | Unit or interpretation |
| --- | --- | --- |
| Horizon | 1 | Day |
| Initial reference price | 100 | Currency per asset unit |
| Drift | 0 | Currency per asset unit per day |
| Volatility | 1 | Currency per asset unit per square-root day |
| Request sizes | 1, 5, 20 | Asset units |
| Rates by size, per dealer side | 50, 20, 5 | Requests per day before the flow split |
| Logistic intercepts | 2, 1.5, 1 | Dimensionless |
| Logistic slopes | 2, 1.5, 1 | Inverse-price units |
| Flow probabilities | Standard 0.7, costly 0.3 | Independent request labels |
| Cost per filled unit | Standard 0, costly 0.02 | Currency per asset unit |
| Initial inventory and cash | 0 and 10000 | Asset units and currency |
| Hard inventory range | -40 to 40 | Asset units |
| Terminal inventory charge | 0.01 times absolute final inventory | Currency |
| Fixed quote offset | 0.5 | Currency per asset unit |
| Seed | 2026 | Nonnegative integer |

Rates are specified separately for each size on each side. The total opportunity rate is therefore $2(50+20+5)=150$ per day. Flow probabilities split these opportunities and do not multiply the total rate. Sizes refer to asset units, with no hidden face-notional or basis-point conversion. All price, drift, volatility, fill-slope, and cost inputs must use the declared compatible units.

The arithmetic price process may take any real value. Cash may be negative, and short inventory is allowed within the hard limit. There is no financing constraint or market impact. The synthetic flow charge represents residual execution cost and does not also alter the price path.

## Sampling and information

`generate_tape` samples an aggregate Poisson count over the horizon, then sorts independent uniform request times conditional on that count. This is an exact construction of a homogeneous Poisson process. Request sizes are sampled proportional to their per-side rates, sides are equiprobable, and flows use their configured probabilities.

For each successive time interval, including the interval from the last request to the horizon, reference-price increments satisfy

$$
\Delta S=\mu\Delta t+\sigma\sqrt{\Delta t}\,Z,\qquad Z\sim N(0,1).
$$

NumPy `SeedSequence` creates three random streams: opportunities and marks, price innovations, and execution uniforms. Changing volatility leaves request identities and execution draws unchanged. Both policies receive the identical immutable tape. The configuration, seed, package versions, source-file fingerprint, and tape checksum identify the run. Exact byte reproducibility is verified in the locked environment on this machine.

Market configurations and event tapes copy supplied sequences into tuples before validation. Subsequent edits to caller-owned lists cannot change a constructed scenario or tape.

A `QuoteContext` contains only the current RFQ, dealer balances, known horizon, and configured fill model. It contains neither the execution draw nor future prices. The engine reveals execution draws only in the completed event log. Custom policies must themselves be deterministic for deterministic replay.

## Policies and execution

`FixedSpread` returns the configured constant offset. `static_quote` reuses the [single-request optimizer](static-quoting.md) separately for each size bucket. That optimizer assumes zero inventory and flow costs. Applying it here is a baseline policy, and carries no claim of optimal dynamic control under costs or inventory limits.

For an admissible request, execution occurs exactly when the saved uniform draw is strictly less than the logistic fill probability. Fills execute the full request size. A request that would leave the hard inventory domain is blocked before invoking the policy. Its quote is blank, effective execution probability is zero, balances are unchanged, and its requested volume remains in the service denominator.

Boundary checks and trade posting share one position projection. It adds the decimal representations of the current position and signed quantity using rational arithmetic. Integral results remain Python integers, and fractional results are converted to floats. This avoids rejecting an intended $0.1+0.2=0.3$ boundary fill and preserves unit changes in large integer positions. Genuine overshoots are rejected. Prices, cash, and PnL retain floating-point arithmetic and their reconciliation checks.

## Ledger and reconciliation

Dealer-side transitions follow the [model contract](model-contract.md). Each fill earns $z\delta$ of spread revenue and incurs $zc$ of flow cost. The dealer holds its post-trade inventory until the next event.

With $X_T$ denoting cash after trade and flow-cost entries, the terminal result is

$$
\mathrm{PnL}_T=X_T+q_TS_T-(X_0+q_0S_0)-\ell(q_T),
\qquad \ell(q_T)=\nu|q_T|.
$$

It independently reconciles as

$$
\mathrm{PnL}_T=
\sum_{\mathrm{fills}}z\delta-\sum_{\mathrm{fills}}zc
+\sum_jq_{j-1}(S_j-S_{j-1})-\ell(q_T).
$$

The price sum covers all request times and the terminal interval. Inventory exposure is $\sum_jq_{j-1}^2\Delta t_j$, in asset-unit squared times time. A future risk objective can multiply this exposure by the relevant variance and risk coefficient. It is currently reported separately from economic PnL.

The terminal charge is subtracted once from reported PnL. It does not create a fictional closing trade or change the logged trading cash and inventory. `terminal_marked_wealth` is before this charge. The terminal ledger row records the charge explicitly.

The summary separates event hit ratio from size-weighted hit ratio, and includes service by flow. Inventory-blocked requests remain in both opportunity counts and requested volume. A path or flow with zero requests has an undefined ratio, exported as JSON `null`.

For the [raw-target policies](hit-ratio-targeting.md), the summary also reports the running service penalty and time-averaged instantaneous expected service. Five-point quadrature splits at RFQs and policy interpolation knots. These objective costs do not change cash or the cash-PnL ledger. An optional common evaluation target also charges supported baseline policies the same running penalty.

## Implementation responsibilities

| Module | Responsibility |
| --- | --- |
| `events.py` | Market configuration, immutable request/tape records, opportunity and price sampling |
| `accounting.py` | Dealer-side quantities, cash updates, and marked wealth |
| `policies.py` | Current-information context and baseline quote functions |
| `simulation.py` | Boundary enforcement, execution, ledger snapshots, attribution, and service metrics |
| `cli/simulate.py` | Configuration loading, shared-tape comparison, CSV/JSON delivery, and plotting |

The implementation has no Streamlit dependency. The final application will call the same generation and replay functions. One saved path illustrates the mechanism. A policy-performance claim requires repeated independent paths and uncertainty estimates in the later comparison study.

The current engine uses logistic RFQ execution probabilities. G2017's exponential executed-trade intensities require a separately documented opportunity/intensity mapping before simulation-based reproduction. The source-specific reproduction cannot inherit this toy configuration implicitly.
