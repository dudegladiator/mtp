# Matched attained-service comparisons

The [quality-target study](quality-targeting.md) compared fixed preferred targets. Its policies attained different service, so a PnL difference could reflect both service volume and flow allocation. This study instead calibrates raw and quality target families to the same **forward expected time-average quality service**, then compares their economic outcomes.

These are declared synthetic experiments using the existing BC2026 raw and N2026 quality mechanisms. They are curves over a specified policy family, not certified globally optimal constrained frontiers or reproductions of the source's larger tables.

## Fixed comparison contract

Within each comparison, both policies use the same request process, logistic fill models, drift, volatility, hard inventory limit, terminal costs, risk aversion, and cost estimates. The actual execution market is separate from those estimates. Quality weights are fixed before searching target levels.

The reference metric uses actual synthetic costs:

$$w_c^{\mathrm{reference}}=\exp(-s c_c^{\mathrm{actual}}),\qquad
\bar h_Q=\frac1T\mathbb E\int_0^T h_Q(t,q_t)dt.$$

The original weighted request intensity includes blocked requests. Both policies are scored using these same reference weights. The quality policy's construction weights use the common cost estimates, $\exp(-s c_c^{\mathrm{estimate}})$. The raw policy uses unit construction weights. This distinction matters in estimation-error cases: neither matching nor evaluation silently switches to the quality policy's misestimated metric.

The construction strength is held fixed within a family while its preferred target changes. Reported economic outcomes are net marked PnL and PnL minus inventory risk. The evaluation target has **zero service-penalty strength**, so separately calibrated construction preferences do not contaminate the economic comparison. Actual flow costs remain unweighted cash charges. A cost-aware risk-only policy is shown as a reference point, without claiming its attained service is matched.

Matching expected service does not match its statewise dispersion or inventory exposure. Raw and quality construction penalties also use different service definitions and request-intensity normalizations. The two strength families expose some preference sensitivity; they do not isolate a normalization-free causal effect of weighting or solve a hard expected-service constraint globally. Comparisons across different actual-cost cases also use different reference weight vectors. Interpret the matched economic differences within each declared case and family.

## Calibration and overlapping ranges

For each raw/quality family and positive strength:

1. Solve and forward-evaluate the configured increasing list of preferred target levels.
2. Record the minimum and maximum attained reference service at those sampled levels. Form their overlapping range across the two families.
3. Retain requested service levels outside that overlap with `outside_overlap` status. Do not extrapolate.
4. Select the first adjacent sampled pair crossing the requested service level and bisect that bracket. A sampled endpoint already within tolerance can be used directly. Global monotonicity is not assumed, and the first-crossing rule does not select a branch for its profitability.
5. Stop only when the absolute per-policy service error is at most the declared tolerance; otherwise fail calibration rather than report a matched point.

The saved settings use preferred levels 0.02/0.2/0.4/0.6 and baseline strengths 5/20. Baseline matched quality-service requests are 10%, 15%, and 20%. Per-policy tolerance is $10^{-4}$, or 0.01 percentage point, so pair mismatch is at most 0.02 percentage point before numerical refinement. Every calibrated target, bracket, iteration count, attained service and mismatch is exported. All evaluated target levels, including search evaluations, appear in `curves.csv`.

Calibration uses the actual synthetic market and reference weights as an offline experimental benchmark, including in the cost-estimation ablations. This oracle alignment is supplied equally to both families; it is not a calibration procedure available to a dealer who does not know the true costs. The error cases compare misestimated quote constructions after matching with that offline benchmark, rather than establishing live robustness without oracle information.

Calibration uses deterministic forward expectations, never Monte Carlo outcomes. Mean realized path ratios and expected time-average service remain separate quantities. Undefined realized denominators are retained and counted explicitly.

## Numerical and statistical error

The primary finite-state HJB uses 240 time steps and forward evaluation uses 60 maximum-step intervals with the evaluator's existing adaptive tolerances. For each matched policy, the study separately halves the forward maximum step with the same policy and then doubles HJB steps at the same calibrated construction target. It records economic and service changes, initial quote changes, fine dual residuals, and the resulting fine pair mismatch. This checks numerical stability of a fixed calibrated pair; it is not a recalibrated fine-grid experiment or a certified error bound.

The inventory lattice uses exact request-size jumps and the declared hard limit, rather than a continuous-state interpolation approximation. The request-size mix experiment preserves expected requested volume while changing its composition.

For each matched pair, 32 shared independent path seeds provide a variance pilot. The final path count is the smallest integer between 128 and 1024 whose projected Student 95% half-width is at most 0.5 currency for **both paired net PnL and paired risk-adjusted PnL**, using pilot standard deviations. If the cap prevents that projection, the cap and unmet precision are reported. The budget is fixed before final replay.

Final seeds are disjoint from pilot seeds. Pilot rows are exported separately and excluded from final means and confidence intervals. Within a seed, both policies replay the identical request tape, reference prices and fill uniforms. Student intervals use independent paths as the sampling unit. The same seed streams are reused across cases and service levels, so intervals are marginal, not simultaneous guarantees. An observed final half-width can exceed its pilot projection; the final budget is not increased after seeing results.

## Compact robustness design

The [scenario](../configs/frontier-scenario.json) retains the Week 9 one-day market, inventory cap 20, sizes 1/5/20, per-side rates 5/2/0.5, equal flow probabilities, zero drift and terminal cost, and risk aversion 0.03. Its seed starts at 42026, separate from earlier experiment packs. Sensitivity is fixed at 3 within all families; reference weights are recomputed from each case's declared actual costs and held constant during that case's search.

| Case | Actual high-flow cost | Common estimated high-flow cost | Volatility | Per-side size rates |
| --- | --- | --- | --- | --- |
| Baseline | 0.8 | 0.8 | 1 | 5/2/0.5 |
| Equal costs | 0 | 0 | 1 | 5/2/0.5 |
| Small cost gap | 0.2 | 0.2 | 1 | 5/2/0.5 |
| Higher volatility | 0.8 | 0.8 | 1.5 | 5/2/0.5 |
| Smaller requests | 0.8 | 0.8 | 1 | 12.5/2/0.125 |
| Underestimated cost | 0.8 | 0.4 | 1 | 5/2/0.5 |
| Overestimated cost | 0.8 | 1.2 | 1 | 5/2/0.5 |

Low-flow actual and estimated cost is zero throughout. The smaller-request mix retains raw request-volume intensity 50 asset units/day. Robustness cases use strength 20 and request a 15% attained reference service match. Equal costs provide the unit-weight neutral control. Estimation errors affect both policies' supplied costs and the quality construction weights, while evaluation continues to use actual reference weights. These are synthetic cost-estimation ablations; learned costs and drift-estimation errors are outside this experiment.

## Reproduction

```bash
uv run --locked python -m mtp.cli.compare_frontiers
```

The command computes and renders before writing exports. It saves effective inputs, source fingerprint, environment, all sweep/search evaluations, pilot and validation rows, full forward/paired summaries, numerical checks, four figures and separate single-run timings. [Saved results](../results/service-frontiers/README.md) describe observed outcomes and limitations. Streamlit integration remains the next capability.
