# Raw-target reconstruction and flow-cost study

Two separate experiments extend the [raw-target mechanism](hit-ratio-targeting.md). BC2026 supplies the model and numerical figure targets. The two-flow experiment is our controlled information comparison. Neither establishes empirical trading performance or the benefit of quality weighting.

## Conditional BC2026 reconstruction

The [source audit](source-audit.md) and [extraction record](../data/bc-2026/README.md) pin the PDF and graphical observations. A bounded search on 25 November 2026 did not locate an executable supplement. Volatility, the complete unit normalization, inventory spacing, time step, interpolation tolerances, and stationary-policy extraction remain unconfirmed. A graphical match cannot identify those missing inputs.

| Input | Treatment |
| --- | --- |
| Published requests | Sizes 1/5/20 million notional; rates 500/200/50 per side per day; logistic intercept and slope 2/1.5/1 |
| Published control inputs | Preferred service 0.1, risk coefficient 1, inventory cap 100 million, horizon 1 day, terminal cost zero |
| Chosen normalization | Price offsets in basis points, inventory in million notional, cash in basis point times million notional |
| Chosen market state | Volatility 1 basis point per square-root day, zero drift, zero initial inventory/cash, zero flow costs |
| Chosen discretization | Inventory step 1 million, explicit Euler with 3000 steps/day and the existing exact logistic Hamiltonian/dual routines |
| Chosen policy extraction | Freeze quotes at time zero of solve horizons 0.25, 0.5, and 1 day; evaluate each final frozen policy for one day |
| Approximation scope | Numerical HJB and quadratic value proxy with nonlinear dual execution; the source's other approximation variants are outside this study |

The cash unit is normalized spread times notional. It is not a dollar PnL estimate. Reference-price level has no effect on these price-independent controls or expected incremental wealth with zero drift.

A `StationaryPolicy` freezes one supported control policy at a declared solution time. The solve horizon may differ from the execution horizon; request sizes, rates, volatility, drift, flow identities/probabilities, inventory limits, and terminal convention must still match. Time-independent execution does not by itself prove an optimal stationary solution.

The CLI reports adjacent-horizon changes in all admissible initial quotes and statewise service. Only a measured final quote change below 1e-4 receives `stationarity_converged=true`. This is empirical convergence on the chosen lattice, not an infinite-horizon theorem. At strength 10, a separate 3000-to-6000-step check records both aligned full-value and initial quote/service differences. No spatial convergence bound or all-strength time-refinement claim is made. Volatility 0.5/1/2 sensitivity exposes the impact of the missing source input.

For frozen controls, the inventory chain has a constant generator. Forward evaluation exponentiates the sparse augmented generator, including additive reward rates. Reward rows are rescaled before exponentiation to keep currency magnitudes from inflating the matrix norm, then restored. Reward coordinates never feed back into probabilities. This avoids the tiny negative probabilities observed with explicit DOP853 at the published arrival rates. Finite-horizon policies retain DOP853 with its supplied tolerances; the matrix exponential has its own floating-point numerical accuracy and does not interpret those tolerances as error bounds. No probability clipping is used.

The [saved reconstruction](../results/bc-reconstruction/README.md) compares 28 selected graphical observations: six tail-inventory points in each of Figures 1 to 3 and ten service/objective observations in Figure 5. Figure 4 is a qualitative quote-sensitivity reconstruction. Unselected curves and the remainder of the figures have no quantitative match claim.

## Controlled heterogeneous-flow experiment

The [scenario](../configs/flow-cost-scenario.json) has one bond, the existing 1/5/20 size ladder, rates 5/2/0.5 per side per day, equal low/high flow probabilities, volatility 1, inventory cap 20, zero drift/terminal cost, risk aversion 0.03, and preferred service 0.2. The [study](../configs/flow-cost-study.json) crosses strengths 0/5/20 with cost gaps 0/0.2/0.8. The high-flow actual cost is low-flow actual cost plus the gap. These are deterministic residual-cost proxies charged per filled unit, not fitted adverse-selection or markout estimates.

| Policy | Construction objective | Cost estimates used in quotes |
| --- | --- | --- |
| `risk_only` | Spread minus actual flow costs and inventory risk | Actual low/high costs |
| `raw_unaware` | Raw service penalty plus inventory risk | Zero for both flows |
| `raw_informed` | Raw service penalty, flow costs, and inventory risk | Actual low/high costs |

For each case, all policies execute in the same actual market and are evaluated against the same target, service strength, inventory risk, and true costs. Cost estimates affect quote construction only; the ledger and forward rewards charge actual costs. Matching logic permits differences in estimated costs while rejecting other market mismatches. Both the numerical and quadratic uncoupled policy wrappers obey this distinction.

The common evaluated objective is

$$J=\mathbb E[\mathrm{net\ marked\ PnL}]-\tfrac12\gamma\sigma^2\mathbb E\int q_t^2dt-\tfrac12\kappa\Lambda\mathbb E\int(h_t-h_*)^2dt.$$

Here $\Lambda$ is original total requested-volume intensity, including blocked opportunities. Flow-level expected service divides filled volume by that flow's original expected requested volume. A zero-probability flow retains an undefined (`null`) service ratio. Per-flow fills, volume, spread revenue, and charged costs reconcile with aggregate totals. Replay samples retain each path's requested-volume denominator.

All policies use identical RFQ tapes within a path. The study reuses seeds 2026 to 2153 across cases. Means and Student 95% intervals use 128 independent paths, and differences are formed within each paired path. Cases and metrics are dependent; intervals are marginal, with no multiple-comparison guarantee. The first 32 seeds were a budget pilot for gap 0.8, strength 20: paired objective standard error was about 0.599, suggesting a 128-path half-width near 0.6. The final budget is fixed; neutral/adverse estimates and intervals containing zero are retained.

Zero actual costs make the two raw policies identical. Zero strength reduces the informed raw policy to the equally informed risk-only policy. At nonzero costs, zero strength does not remove the information difference between an unaware and informed model.

These comparisons fix the preferred target and penalty, not attained service. Changes in cost information can change service. They therefore do not isolate a quality-weighting benefit and do not form matched-service frontiers. The [results](../results/flow-cost-comparison/README.md) establish the baseline and accounting needed before quality-adjusted targeting and later service matching.

## Commands and provenance

```bash
uv run --locked python -m mtp.cli.reconstruct_raw_target
uv run --locked python -m mtp.cli.compare_flow_costs
```

Each command accepts `--config`, `--study`, and `--output-dir`; reconstruction also accepts `--source-data`. Its quote curve uses the smallest configured request size, records that choice as `quote_size`, and labels the plot with the effective size. Inputs, full case metrics, source fingerprint, CSV data, plots, and separate single-run timings are exported. Source PDF/marker checksums are checked before reconstruction. Computation and rendering complete before export writes begin. Timings vary; other generated outputs are deterministic in the locked environment. See [verification](reviews/raw-target-studies.md).
