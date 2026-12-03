# Inventory-aware RFQ quoting with raw and quality-adjusted service targets

**MTP-1 research report draft.** Harsh Gupta, IIT Kharagpur. Evidence baseline: the saved research packs in commit [ab7328798b8c0bb6e624450c6059f7054a4aaafa](https://github.com/dudegladiator/mtp/tree/ab7328798b8c0bb6e624450c6059f7054a4aaafa). This document synthesizes the implemented methods and recorded experiments. It is not an empirical trading study or a claim that every source-paper experiment has been reproduced.

## 1. Research question and main conclusion

A bond dealer must decide how aggressively to quote each request for quote (RFQ). Tighter quotes can win more business, but the resulting inventory carries price risk and some flow is more expensive to serve. A raw service metric counts all filled volume equally, regardless of its residual cost. Quality-adjusted targeting changes which flow contributes most to the service objective.

The central question is whether quality targeting improves economic outcomes when the raw and quality policies provide the same **attained expected quality service**, with the same market and cost information. The saved small synthetic study finds an advantage in several declared regimes, with lower costly-flow service and lower total raw service. The evidence does not establish a uniform advantage: equal costs give identical policies, several marginal confidence intervals include zero, and cost overestimation largely removes the expected benefit. [Matched-service evidence](../results/service-frontiers/README.md)

The contribution of this MTP-1 work is a verified implementation chain, selected graphical reconstructions, and an additional controlled comparison. The underlying inventory, approximation, raw-target and weighted-target mechanisms are attributed to their source papers.

## 2. Paper progression and reproduction status

| Reference | Method used in this project | Implemented scope | Evidence and limit |
| --- | --- | --- | --- |
| Olivier Guéant, *Optimal market making*, G2017, collected as arXiv:1605.01862v5 | Linear marked wealth with a running inventory-risk penalty and a reduced inventory HJB | One-bond inventory reference; a separate source-unit exponential-intensity benchmark | Sixteen selected Model B markers from Figures 8 and 9 agree under a declared zero-terminal-cost assumption. The author's exact numerical terminal convention remains unconfirmed. [Results](../results/baseline-validation/README.md) |
| Philippe Bergault, David Evangelista, Olivier Guéant and Douglas Vieira, *Closed-form approximations in multi-asset market making*, BEGV2021, collected as arXiv:1810.04383v5, a 2022 revision | Quadratic value approximation and coefficient equations | One-bond accuracy/performance study and bounded two-bond covariance benchmark | Twenty-four selected graphical observations from Figures 8 to 11 agree within extraction uncertainty. The full published ordinate set and PnL histograms are outside scope. [Source benchmark](../results/begv-two-bond/README.md) |
| Alexander Barzykin and Axel Ciceri, *Bond Market Making with a Hit-Ratio Target*, BC2026, collected as arXiv:2604.20406v2 | Size-weighted instantaneous service penalty and scalar dual control | Exact numerical raw-target control, compatible quadratic policy and conditional graphical reconstruction | Twenty-eight selected observations from Figures 1 to 3 and 5 agree under explicit missing-input assumptions. Figure 4 is a qualitative sensitivity reconstruction. [Results](../results/bc-reconstruction/README.md) |
| Bouna Niang, *Quality-Adjusted Hit-Ratio Targeting in Corporate Bond Market Making*, N2026, collected as arXiv:2605.30643v1 | Fixed residual-cost weights in the service numerator, denominator and scalar dual | One bond, two flows, known or deliberately misestimated synthetic costs, numerical control and matched-service comparisons | The weighted mechanism is implemented and checked. The larger 20-bond source tables are not reproduced because a complete generator and executable parameter set were not recovered. [Quality study](../results/quality-comparison/README.md) |

The [paper collection](../papers/README.md) and [manifest](../papers/manifest.json) pin source bytes and versions. The [source audit](source-audit.md) records equation locators, units, numerical choices and unresolved inputs. BC2026 and N2026 are treated as the collected research preprints. Graphical agreement does not identify an unreported parameter uniquely.

## 3. Common model and accounting

The core comparison has one bond, a finite inventory lattice and full fills. RFQs have a side, size and flow label. The reference price follows arithmetic Brownian dynamics,

$$dS_t=\mu\,dt+\sigma\,dW_t.$$

| Symbol | Meaning | Unit in the common synthetic experiment |
| --- | --- | --- |
| $X_t,q_t,S_t$ | Cash, signed dealer inventory, reference price | Currency; asset units; currency per asset unit |
| $T,Q,z_j$ | Horizon, hard inventory cap, request size | Day; asset units; asset units |
| $\delta^b,\delta^a$ | Dealer bid/ask offsets from reference | Currency per asset unit |
| $\lambda_j,f_j(\delta_j)$ | Original opportunity intensity and conditional fill probability for a side/size/flow mark $j$ | Requests per day; dimensionless |
| $c_j,\widehat c_j$ | Actual cost and cost estimate supplied to the quoting policy | Currency per filled asset unit |
| $\gamma,\kappa,s$ | Inventory-risk aversion, service strength, quality sensitivity | Inverse currency; price; inverse cost |
| $a_j=z_j\lambda_j$ | Original requested-volume intensity | Asset units per day |
| $w_j$ | Fixed service-quality weight | Dimensionless |

Here $\lambda_j$ includes the probability of its flow label. A positive inventory is long. A client sale fills the dealer's bid $S-\delta^b$, increasing inventory by $z$; a client purchase fills the ask $S+\delta^a$, reducing inventory by $z$. A request that would cross the hard cap cannot fill.

For example, buying ten units at a bid of 99.9 when the reference is 100 increases marked wealth by one currency unit before costs and later price changes. A per-filled-unit cost $c$ reduces cash by $zc$ once. Terminal marked PnL is the change in $X+qS$, after declared flow and terminal charges. Running inventory risk is an objective cost, not another cash debit. The implementation reconciles

$$\mathrm{PnL}
=\mathrm{spread\ revenue}-\mathrm{actual\ flow\ costs}
+\mathrm{inventory\ price\ PnL}-\mathrm{terminal\ cost}.$$

The [model contract](model-contract.md) fixes signs and dimensions. Paper-specific reconstructions retain their source units; the generic experiment does not silently interpret an asset unit as a currency amount of real bond notional.

## 4. From static quotes to inventory-aware control

### Static margin versus execution

The common logistic fill curve is

$$f(\delta)=\frac{1}{1+\exp(\alpha+\beta\delta)},\qquad \beta>0.$$

Without inventory risk or costs, a quote maximizes $\delta f(\delta)$. With a per-unit continuation/cost slope $p$, define a Hamiltonian that excludes both request size and arrival rate:

$$H(p)=\sup_{\delta\in\mathbb R}f(\delta)(\delta-p).$$

Writing $x=W_0(e^{-\alpha-\beta p-1})$, the optimum is

$$\delta^*(p)=p+\frac{1+x}{\beta},\qquad H(p)=\frac{x}{\beta}.$$

The implementation uses the equivalent Wright omega expression to avoid forming a large exponential. Wider quotes earn more on a fill but reduce its probability. Costs and inventory continuation value change the effective argument $p$. Signed offsets are allowed, so inventory reduction or a strong service preference can justify quoting through the reference price. [Static derivation](static-quoting.md) and [saved example](../results/static-quotes/README.md)

### Numerical inventory HJB

This is the policy's supplied-model HJB: construction uses cash dynamics with estimated costs $\widehat c_j$. Replay and forward evaluation instead charge actual costs $c_j$, so construction values and evaluated economic outcomes can differ when costs are misestimated.

For the risk-only problem,

$$\sup_\delta\mathbb E\!\left[
X_T+q_TS_T-\nu|q_T|
-\frac{\gamma\sigma^2}{2}\int_t^Tq_u^2\,du
\right],$$

the linear-wealth ansatz is $V=X+qS+\theta(t,q)$. For a mark whose filled inventory jump is $\epsilon_jz_j$, with $\epsilon_j\in\{-1,+1\}$,

$$p_j=\widehat c_j+
\frac{\theta(t,q)-\theta(t,q+\epsilon_jz_j)}{z_j}.$$

The reduced backward equation combines drift, inventory risk and admissible quote rewards:

$$\partial_t\theta+\mu q-\frac{\gamma\sigma^2q^2}{2}
+\sum_j a_j I_j(q)H_j(p_j)=0,\qquad
\theta(T,q)=-\nu|q|.$$

The finite-state reference applies explicit Euler under a conservative outgoing-rate step restriction. Quotes interpolate the value correction in time, then take exact lattice differences. Blocked jumps are suppressed, not reflected or clipped into the domain. Forward evaluation and replay enforce the same limits. [Inventory derivation](inventory-control.md)

### Quadratic approximation

Following BEGV, approximate $\theta$ by $-A(t)q^2-B(t)q-C(t)$ and expand the Hamiltonians to second order. This replaces a value table across inventories with coefficient equations. The resulting policy still applies the exact quote map to its approximate continuation slopes and obeys actual execution limits.

The approximation derivation omits capacity indicators. Its largest errors can therefore occur around capacity transitions, including transitions caused by large requests at otherwise central inventories. An approximate value is not an achieved payoff: policy performance must be evaluated separately using the forward law or replay. The implementation requires zero terminal charge for this quadratic closure. [Full derivation](quadratic-approximation.md)

The two-bond extension replaces scalar inventory risk with $q^\top\Sigma q$ and uses matrix coefficients. It tests cross-inventory quote effects and the zero-correlation separable limit. It is a bounded covariance benchmark, not a large-portfolio trading system or a multi-asset PnL backtest. [Two-bond method](two-bond-benchmark.md)

## 5. Raw and quality-adjusted service control

The raw expected instantaneous service is

$$h_R(t,q)=
\frac{\sum_j a_j I_j(q)f_j(\delta_j(t,q))}
{W_R},\qquad W_R=\sum_j a_j.$$

The original denominator includes requests blocked by inventory limits. The BC2026 mechanism subtracts the running objective cost

$$\frac{\kappa W_R}{2}(h_R-h_*)^2.$$

This is a soft, two-sided preference for instantaneous expected service. It is neither a hard minimum fill commitment nor a penalty applied to a final realized path ratio.

For quality targeting, the implemented factory forms $w_j=\exp(-s\widehat c_j)$. More expensive estimated flow contributes less to weighted service, while its actual economic rewards remain unweighted:

$$W_Q=\sum_j a_jw_j,\qquad
h_Q(t,q)=\frac{\sum_j a_jw_j I_j(q)f_j(\delta_j(t,q))}{W_Q}.$$

Both policies retain the full actual cost $z_jc_j$ in cash on a fill. Quality weights change the service criterion, not the amount charged in the economic ledger.

The exact dual remains scalar. For positive strength, quality control solves

$$\frac{\xi}{\kappa}+h_Q(\xi)-h_*=0,\qquad
\delta_j^*=\widetilde\delta_j(p_j-w_j\xi).$$

Here $\widetilde\delta_j$ is the static quote map defined above. The derivative of the dual equation is positive, enabling a bracketed safeguarded Newton solve. Independent direct optimization in fill-probability coordinates checks selected controls. Unit weights recover raw control; zero strength recovers the corresponding cost-aware risk-only control. A common positive weight other than one preserves the service ratio but rescales the effective penalty strength. A weighted quadratic closure is not claimed. [Raw-target derivation](hit-ratio-targeting.md) and [quality derivation](quality-targeting.md)

Three service quantities remain distinct:

| Quantity | Interpretation |
| --- | --- |
| Preferred level $h_*$ | Construction parameter in the policy objective |
| $\bar h_Q=T^{-1}\mathbb E\int_0^T h_Q(t,q_t)\,dt$ | Forward expected time-average quality service |
| A path's weighted filled/requested ratio | Realized volume ratio with a random denominator, undefined if that denominator is zero |

The mean of realized path ratios need not equal forward expected service. Undefined realized ratios are retained and counted rather than replaced by zero. The statewise service penalty also depends on $\mathbb E[(h-h_*)^2]$, not merely the squared deviation of mean service.

## 6. Event replay and independent validation

The event engine samples opportunities independently of the policy. A tape fixes requests, reference-price innovations and execution uniforms. Each policy quotes using current observable state; future innovations and uniforms are not policy inputs. Within a path, policies replay the same tape. Across paths, independent seeds provide the sampling units for uncertainty.

An independent forward inventory law propagates state probabilities and additive rewards for supported price-independent policies. Agreement between this law and Monte Carlo supplies a separate check from simply rerunning the same simulator. Hand-worked accounting, static first-order conditions, independent optimization, limiting cases, dual residuals and time refinement provide complementary evidence. [RFQ simulation](rfq-simulation.md), [baseline validation](baseline-validation.md) and [verification records](reviews/service-frontiers.md)

In the saved 512-path baseline study, the inventory policy reduces exposure relative to static quoting while slightly lowering expected net PnL:

| Forward quantity | Static quote | Inventory control |
| --- | ---: | ---: |
| Net PnL, currency | 34.144120 | 33.184784 |
| Integrated squared inventory, asset units squared times day | 200.674431 | 87.125385 |
| PnL minus inventory risk, currency | 24.110398 | 28.828514 |

The paired control-minus-static risk-adjusted difference has mean 4.423026 and marginal 95% interval [2.935655, 5.910397]. Its net-PnL interval [-2.738871, 0.065135] includes zero. Lower inventory exposure and a higher penalized objective do not imply higher cash profit. [Baseline data and definitions](../results/baseline-validation/README.md)

The single-bond approximation study demonstrates why both average and worst-case errors matter:

| Synthetic regime | Occupation-weighted quote RMSE | Maximum quote error | Reference expected risk objective | Quadratic expected risk objective |
| --- | ---: | ---: | ---: | ---: |
| Baseline | 0.051709 | 0.702347 | 28.931603 | 28.886481 |
| Tight capacity | 0.503462 | 0.920352 | 23.852331 | 22.724352 |

Quote errors use currency per asset unit; objective values use currency. The approximation is useful in the baseline but less accurate under tight capacity. The study separately records coefficient solve time, quote-query time and array storage, so a faster coefficient solve is not presented as a universal per-quote speedup. [Approximation evidence](../results/approximation-comparison/README.md)

## 7. Source reconstructions and their limits

The source-based benchmarks and the harmonized synthetic experiments answer different questions.

| Benchmark | Recorded evidence | What remains unresolved |
| --- | --- | --- |
| G2017 Model B | All 16 selected markers agree within graphical tolerance; parameters retain source units | Numerical terminal cost is declared as zero rather than recovered from the author |
| BEGV Section 6 | All 24 selected observations, representing 20 unique queries, agree with their respective numerical/approximation markers | Unselected ordinates and published Monte Carlo PnL histograms are not reproduced; stable initial quotes do not establish uniform transient-value accuracy |
| BC2026 | All 28 selected Figures 1 to 3 and 5 observations agree within three-pixel uncertainty under declared assumptions | Numerical volatility, normalization, discretization and stationary-policy interpretation remain unconfirmed; Figure 4 is qualitative |
| N2026 | Weighted mechanism and reduction checks implemented in a declared one-bond/two-flow experiment | Complete 20-bond generator, covariance/seed record and exact larger-table reproduction remain unavailable |

Evidence: [G2017 pack](../results/baseline-validation/README.md), [BEGV pack](../results/begv-two-bond/README.md), [BC2026 pack](../results/bc-reconstruction/README.md), [N2026 mechanism pack](../results/quality-comparison/README.md).

The BC reconstruction freezes the initial quotes of a finite-horizon solve before its stationary forward experiment. Its horizon and volatility sensitivities are recorded. This is measured stability under a declared interpretation, not proof that the original source used the same choices or an independently solved infinite-horizon optimum.

## 8. Why matched attained service is necessary

The equally informed quality study first held preferred targets and strengths fixed. Its policies delivered different service, so an observed economic difference combined service quantity and allocation effects. It could demonstrate the mechanism but could not isolate a matched-service comparison. [Fixed-preference results](../results/quality-comparison/README.md)

The main study instead fixes a reference quality metric and calibrates the two policy families separately:

1. Hold the request process, fill curves, drift, volatility, cost estimates, inventory constraints and risk settings constant within each pair.
2. Fix reference weights $w_j^{\mathrm{ref}}=\exp(-s c_j^{\mathrm{actual}})$ before target search.
3. Sweep preferred targets at each declared strength and compute attained reference service with the forward law.
4. Restrict comparisons to the overlapping sampled range. Select the first adjacent crossing and bisect; do not assume global monotonicity or extrapolate.
5. Stop at the per-policy matching tolerance, then compare net PnL and PnL minus inventory risk with **zero evaluation service penalty**.

The cost-aware risk-only policy is a reference point, not an additional matched policy. The two target families use different service definitions and penalty normalizations. Matching their expected service does not equate statewise dispersion or prove a globally optimal constrained frontier. Actual reference weights also change between actual-cost regimes, so economic differences should be interpreted within each declared case.

The calibration knows actual synthetic costs, including in cost-estimation experiments. It is an offline comparison benchmark supplied equally to both families, not an implementable calibration procedure for a dealer who lacks true costs. [Comparison contract](service-frontiers.md)

## 9. Matched-service findings

The main configuration has a one-day horizon, inventory cap 20, sizes 1/5/20, rates 5/2/0.5 per side, equal flow probabilities, zero drift and terminal charge, volatility 1 and risk aversion 0.03. Baseline low/high actual and estimated costs are 0/0.8, with quality sensitivity 3. Values below come from [the complete matched-service pack](../results/service-frontiers/README.md) and its [JSON summary](../results/service-frontiers/summary.json).

At strength 20 and approximately 15% attained quality service:

| Forward quantity | Raw target | Quality target |
| --- | ---: | ---: |
| Preferred target used for construction | 0.158516 | 0.196133 |
| Attained expected quality service | 14.997937% | 15.000087% |
| Net PnL, currency | 0.829350 | 1.262481 |
| PnL minus inventory risk, currency | 0.447051 | 0.934427 |
| Actual flow costs, currency | 1.373881 | 0.548723 |
| Integrated squared inventory, asset units squared times day | 25.486581 | 21.870242 |
| Raw expected service | 11.302373% | 9.427792% |
| Low-cost flow service, using its original denominator | 15.735341% | 16.111969% |
| High-cost flow service, using its original denominator | 6.869405% | 2.743614% |

The intuition is allocation. Quality targeting slightly increases low-cost flow service and reduces expensive-flow fills. Gross spread revenue falls, but actual flow costs fall by more, improving expected net PnL. Lower inventory exposure further improves the risk objective. The lower raw service and sharply lower high-cost flow service are material tradeoffs, not missing results.

For this pair, the final paired economic mean is 0.491079 with marginal 95% interval [0.056637, 0.925521]. The net-PnL interval [-0.017121, 0.830179] includes zero. The forward economic difference is 0.487376. The distinction between deterministic forward expectation and a finite-sample interval is retained.

### Compact robustness matrix

The following differences are quality minus raw PnL minus inventory risk, at strength 20 and approximately 15% attained reference quality service. They are case-specific comparisons, not one common metric across all actual-cost regimes.

| Case | Forward economic difference | Final paired mean | Marginal 95% interval | Final independent paths |
| --- | ---: | ---: | --- | ---: |
| Baseline | 0.487376 | 0.491079 | [0.056637, 0.925521] | 291 |
| Equal costs | 0.000000 | 0.000000 | [0.000000, 0.000000] | 128 |
| Smaller cost gap | 0.213973 | 0.010287 | [-0.540440, 0.561015] | 128 |
| Higher volatility | 0.532122 | 0.608686 | [0.074539, 1.142833] | 373 |
| Smaller requests | 0.372069 | 0.162583 | [-0.047465, 0.372632] | 128 |
| Underestimated cost | 1.175621 | 0.750268 | [0.376042, 1.124494] | 184 |
| Overestimated cost | 0.043487 | -0.023589 | [-0.355283, 0.308105] | 452 |

Equal costs provide the neutral reduction control. Smaller separation and the different request-size mix have economic intervals containing zero. The overestimation case has a negative sample economic estimate, and its forward net-PnL difference is approximately -0.000691. Cost underestimation does not establish implementable robustness: matching still uses the actual-cost reference metric offline.

The baseline was also evaluated at strength 5 and service levels 10%, 15% and 20%, and at strength 20 for those same service levels. Both 10% economic intervals include zero; the selected positive 15% and 20% intervals therefore do not establish uniform superiority. The complete table is retained in the [result pack](../results/service-frontiers/README.md).

### Additional estimation-robustness frontier

The compact robustness matrix contains only one underestimation and one overestimation point. An additional deterministic forward study fixes the true high-flow cost at 0.8 and sweeps the cost supplied to both policy families over 0, 0.4, 0.8, 1.2, 1.6 and 2.0. Each pair is independently matched at 15% attained reference-quality service with strength 20. This is our additional synthetic analysis, not a source-paper reproduction or a learned-cost experiment. [Method and results](../results/estimation-robustness/README.md)

| Supplied high-flow cost | Estimation error | Quality minus raw net PnL | Quality minus raw PnL minus inventory risk |
| ---: | ---: | ---: | ---: |
| 0.0 | -0.8 | 0.000000 | 0.000000 |
| 0.4 | -0.4 | 1.123488 | 1.175621 |
| 0.8 | 0.0 | 0.433131 | 0.487376 |
| 1.2 | 0.4 | -0.000691 | 0.043487 |
| 1.6 | 0.8 | -0.189812 | -0.156910 |
| 2.0 | 1.2 | -0.243457 | -0.220095 |

The economic advantage remains positive at supplied cost 1.2 and is negative at 1.6, giving a sampled benefit-loss bracket [1.2, 1.6]. Linear interpolation gives a descriptive crossing at 1.286801, or an overestimation of 0.486801 relative to the true cost. This is not an exact threshold or a confidence interval. The exact zero at supplied cost 0 is a separate unit-weight reduction where raw and quality targets coincide. Across the sweep, quality targeting serves less high-cost flow, but sufficiently severe overestimation also suppresses economically useful flow and reverses the advantage.

## 10. Numerical and statistical accuracy

The main experiment completed eight case/strength combinations, twelve matched pairs, 262 sweep/search target evaluations and 7,404 path-policy rows. These rows contain 384 pilot pairs and 3,318 final validation pairs. [Full verification record](reviews/service-frontiers.md)

| Check | Recorded result | Interpretation |
| --- | --- | --- |
| Per-policy matching tolerance | $10^{-4}$ service fraction | Target-search accuracy, distinct from statistical uncertainty |
| Maximum pair mismatch | 0.000157191 service fraction, or 0.0157191 percentage points | Below the 0.0002 pair tolerance |
| Maximum refined pair mismatch | 0.000157414 service fraction | Fixed-target time refinement remains within the pair tolerance |
| Forward maximum-step halving | Maximum service change about $2.20\times10^{-8}$ | Evaluates the same quoted policy more tightly |
| Doubling HJB steps | Maximum service change about $1.33\times10^{-5}$ | Tests a finer control policy at the fixed calibrated target |
| Fine dual residual and probability mass error | Approximately $1.00\times10^{-11}$ and $8.89\times10^{-16}$ | Solver and forward-law diagnostics on the declared regimes |
| Full saved-data reconciliation | Maximum arithmetic difference $4.44\times10^{-12}$ | Checks accounting, pilot budgets, pairs and intervals independently |
| Source versus installed-wheel exports | Nine deterministic exports identical; timings excluded | Reproduction in the same locked environment, not a cross-platform bitwise guarantee |

Numerical refinement does not recalibrate a new fine-grid matched pair and is not a certified error bound. The inventory lattice uses exact request-size jumps. Increasing the cap changes available actions; it is a model sensitivity, not ordinary spatial convergence of a diffusion grid.

Each pair has a 32-path variance pilot. Its final budget is the smallest integer between 128 and 1024 whose projected Student 95% half-width is at most 0.5 currency for both paired net PnL and paired economic value. Final seeds are disjoint from pilot seeds, and final intervals exclude pilot rows. Budgets are fixed before observing validation outcomes.

Observed half-widths reach 0.591551, exceeding the pilot projection target. The underestimation case's forward economic difference lies above its saved marginal interval. Both observations remain in the dataset without increasing sample counts after seeing outcomes. Intervals estimate path-mean differences, not future single-path PnL, and they are marginal because cases and metrics reuse seed streams.

## 11. Interpretation and limitations

The evidence supports a conditional conclusion: in the implemented synthetic target families, known quality differences can change service allocation and improve economics at matched expected quality service. It also demonstrates when the result is weak or disappears.

The following boundaries remain important:

- Synthetic costs and logistic fills are generating assumptions, not calibrated estimates from RFQ or markout data.
- Cost-estimation errors are controlled ablations. There is no learned-cost model, live uncertainty process or non-oracle service calibration in MTP-1.
- A one-bond/two-flow comparison does not establish results for a large universe, multiple tiers, partial fills, correlated client behavior, market impact or a live execution system.
- Scalar quality weights remain fixed within a comparison. Uniform scaling changes the service penalty normalization, and matched means do not match service dispersion.
- A target penalty can improve the stated objective while reducing cash PnL. PnL minus inventory risk is not a Sharpe ratio or an empirical profitability metric.
- Quadratic value approximation omits capacity indicators in its derivation. Its proxy value, quote error and achieved objective are distinct quantities.
- Graphical reproduction carries extraction uncertainty and declared missing-input assumptions. It does not recover every original implementation choice.
- The source and simulation comparisons use different unit conventions deliberately. Their objective values should not be pooled into one economic ranking.

A single deterministic replay is useful for explaining a quote, fill or inventory update. Statistical conclusions come from the saved multi-path studies and forward expectations, not from choosing a visually favorable path.

## 12. MTP-2 question and remaining report work

The next candidate is uncertainty-aware quality targeting: can a dealer retain useful economic/service behavior when residual costs and therefore quality weights must be estimated, without calibrating targets using unknown true costs?

The smallest continuation should preserve the existing one-bond/two-flow setting, distinguish generating costs from available estimates, compare against equally informed risk-only and raw-target baselines, and predefine both success and failure outcomes. The [MTP-2 proposal](mtp2-proposal.md) develops the literature relationship, candidate mathematical problem and feasibility design. This is proposed work. A novelty claim requires a bounded primary-literature review; uncertainty-aware market making itself is not presented as new.

This report remains a draft for supervisor review. Finalization includes feedback on the model scope and source assumptions, consistency checks against the integrated presentation, a timed human rehearsal, and the final thesis format and slides.

## 13. Reproduction and presentation contract

The offline research commands regenerate their respective packs from declared input files:

~~~bash
uv sync --locked
uv run --locked python -m mtp.cli.validate_baseline
uv run --locked python -m mtp.cli.compare_approximation
uv run --locked python -m mtp.cli.compare_two_asset --config configs/begv-two-bond.json --output-dir results/begv-two-bond
uv run --locked python -m mtp.cli.reconstruct_raw_target
uv run --locked python -m mtp.cli.compare_quality
uv run --locked python -m mtp.cli.compare_frontiers
uv run --locked python -m mtp.cli.compare_estimation_robustness
~~~

These are batch research runs, separate from the interactive presentation. Each pack records effective inputs, units, seed sets, environment and source fingerprint; timings remain separate. Historical packs retain the fingerprints of the code that generated them, rather than claiming that later presentation code produced those bytes.

The presentation should consume shared model functions for small illustrative calculations and saved packs for full research results. It should show source/scenario labels, units, raw and weighted service, flow allocation, numerical accuracy and marginal uncertainty, with downloadable data and static figures. Playback speed should change the display cursor only, not the scientific simulation. The completed integration is verified separately from the historical research evidence.
