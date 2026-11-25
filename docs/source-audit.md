# Source-to-result audit

The collected PDF versions and SHA-256 checksums in [the manifest](../papers/manifest.json) identify the source bytes. Page numbers below refer to the printed pages. This audit selects implementable targets and records inputs still needed before an exact numerical-match claim. G2017 Figures 8 and 9 have a graphical comparison with a declared terminal-cost assumption. Selected BEGV Figure 8 to 11 markers are compared on its published grid. A conditional BC2026 reconstruction compares selected Figures 1 to 3 and 5 observations and reconstructs Figure 4 sensitivity. N2026 source-table targets remain pending.

## G2017: inventory-control foundation

| Audit item | Source and planned treatment |
| --- | --- |
| Model | Section 2.2 Model B, reduced ansatz (3.7) and HJB (3.8). Linear marked wealth with running inventory risk. Model A's exponential utility is a separate objective. |
| Selected figures | Section 6, Figures 8 and 9, Model B circles for IG bid/ask offsets. The baseline reproduction first implements this single-asset case. |
| Published inputs | Section 6, p. 31: IG volatility $5.83\times10^{-6}$ dollars per square-root second, exponential fill intensity $Ae^{-k\delta}$, $A=9.10\times10^{-4}$ per second, $k=1.79\times10^4$ per dollar, request size 50 million dollars face, $\gamma=6\times10^{-5}$ per dollar, $Q/\Delta=4$, $T=7200$ seconds. |
| Normalization | Price is upfront value per one dollar face. Retain seconds, face inventory, and upfront-price offsets in this scenario. Standard CDS spread quotes require an additional pricing conversion. |
| Boundary and scheme | Hard inventory limits from the model. Section 6 describes an implicit scheme with Newton iteration. Time step, Newton tolerances, and numerical ordinate data are unavailable in the collected text. |
| Reference and status | Sixteen Model B circle centers were extracted from the version-pinned PDF. The published-parameter reconstruction declares zero terminal cost and agrees within graphical uncertainty; tightened integration and terminal sensitivity are recorded in [baseline validation](baseline-validation.md). The author's exact terminal convention remains unconfirmed. |

This target uses exponential execution intensities. The logistic model is a shared RFQ building block for subsequent papers.

## BEGV2021: quadratic and two-asset benchmark

| Audit item | Source and planned treatment |
| --- | --- |
| Model and targets | Section 3 approximation, Section 6 Model B numerical example. Prioritize Figures 8 to 11 quote comparisons in the approximation benchmark. |
| Price and risk | Section 6.1, pp. 25 and 26: initial prices 100 euros, drifts $(0.1,-0.1)$ euros/day, volatilities $(1.2,0.6)$ euros/square-root day, correlation 0.5, covariance $\left(\begin{smallmatrix}1.44&0.36\\0.36&0.36\end{smallmatrix}\right)$, $\gamma=8\times10^{-6}$ per euro, horizon 7 days, one tier, no transaction costs. |
| Requests | Logistic opportunity rate 30/day per side and asset, intercept 0.7, slope 30/euro. Section 6.2 discretizes Gamma-distributed sizes into $(6250,12500,18750,25000)$ asset units with probabilities $(0.534,0.350,0.097,0.019)$. |
| Numerical method | Section 6.2: inventory limits $(75000,300000)$, grid $101\times25\times97$ for time and the two inventories, monotone implicit Euler. Equation (22) gives $\theta(T,q)=0$. Enforce model inventory admissibility. |
| Reference and status | [The two-bond benchmark](two-bond-benchmark.md) preserves the published units and rounded size probabilities. Implicit Euler uses damped sparse Newton with relative/absolute residual tolerances $10^{-10}/10^{-8}$ and at most 30 updates. The source's 100 time steps are refined to 200 and 400. Twenty-four selected size-12500 circle centers from Figures 8 to 11 have checksum-pinned extraction data and graphical uncertainty. This does not reproduce all published ordinates or the Monte Carlo PnL figures. |

The collected arXiv revision is from 2022, while the journal citation year is 2021. The [single-bond quadratic study](quadratic-approximation.md) implements the Section 3 method in a declared synthetic scenario, with zero terminal cost and explicit boundary limitations. The [two-bond study](two-bond-benchmark.md) adds the matrix extension and selected Section 6 graphical comparisons, with the source and synthetic scenarios kept separate.

## BC2026: raw service target

| Audit item | Source and planned treatment |
| --- | --- |
| Model and targets | Section 2 objective (8), HJB (9), and dual reduction. Section 3 Figures 1 to 5 in the raw-target reproduction. Figure 1 top-of-book ask, Figure 2 service, Figure 3 dual variable, Figures 4 and 5 penalty sensitivity and desk statistics. |
| Published inputs | Section 3, p. 7: sizes $(1,5,20)$ million notional, rates $(500,200,50)$/day per side, logistic intercepts $(2,1.5,1)$, slopes $(2,1.5,1)$/bp, target 0.1, $\phi=1$, terminal penalty $\eta=0$, horizon 1 day, inventory cap 100 million. Figures 1 to 3 use $\kappa=10$. |
| Scheme and boundaries | Explicit Euler with precomputed Hamiltonian interpolators, implemented in JAX. Preserve inventory admissibility from Section 2. |
| Missing inputs | No numerical volatility value, inventory-grid spacing, time step, or Hamiltonian interpolation tolerances were located. The cash/notional/basis-point normalization must be specified consistently with risk and service penalties. |
| Stationarity and reference | Section 3 describes stationary policies for the forward law while also giving $T=1$. The conditional study freezes initial quotes after 0.25/0.5/1-day solves, measures horizon changes, and evaluates the final frozen policy for one day. Selected graphical reference observations are checksum-pinned. Exact matching remains conditional on the missing inputs. |
| Conditional reconstruction status | [The study](raw-target-studies.md) assumes volatility 1, basis-point offsets, million-notional inventory, step 1, and 3000 Euler steps/day. All 28 selected graphical observations agree within three-pixel uncertainty. Strength-10 time refinement and volatility 0.5/1/2 sensitivity are recorded. This does not establish the original parameter choices or reproduce unselected approximation variants. |

The audit does not establish a published volatility normalization of one. Any reconstruction value must be labelled as our assumption.

The [raw-target mechanism study](hit-ratio-targeting.md) now implements equations (12) to (19), the finite-inventory target HJB, and the quadratic/nonlinear refinement from Section 2.3. Its normalized volatility, lower opportunity rates, risk coefficient, and numerical settings are independently declared. Exact dual controls are checked against direct concave optimization, and common-target forward/replay objectives are verified. That earlier synthetic study does not reproduce the source's Figures 1 to 5. The later [conditional source reconstruction](../results/bc-reconstruction/README.md) retains the published rates and cap, declares missing inputs, and records source-comparison errors. The bounded supplement search on 25 November 2026 found no implementation supplement; query strings, primary records, and retrieval limitations are preserved in [the extraction manifest](../data/bc-2026/extraction.json).

## N2026: quality-adjusted extension

| Audit item | Source and planned treatment |
| --- | --- |
| Relationship and formulas | Section 1.2 identifies the BC2026 extension. Residual-cost inputs are in Section 3, quality weights (13) and (14), scalar dual (21) to (24), and logistic quote map (25) to (28). Appendices A and B describe numerical checks and replication. |
| Implemented mechanism | [The quality study](quality-targeting.md) uses one bond, one aggregate target spanning two flows, fixed per-flow exponential weights, and a numerical inventory HJB. Unit weights recover raw control, zero strength recovers cost-aware risk-only control, and common positive weights rescale penalty strength. Direct optimization validates the dual. Comparisons hold cost information constant and report both service metrics. The separate [matched-service study](service-frontiers.md) calibrates attained reference quality service and records economic differences, uncertainty and numerical error over declared policy families. |
| Larger source experiment | Section 9 Tables 1 and 2 use a synthetic 20-bond universe. Reported main runs use 300 Monte Carlo paths, with a 100-path benchmark and a 5-day horizon. |
| Reproduction gap | A complete universe generator, seed record, covariance matrix, and executable configuration were not located in the collected PDF. Exact larger-table replication remains conditional. |
| Numerical contract | Record the inventory domain, terminal cost, solver and dual tolerances, time step, and generating versus estimated flow costs in the small configuration. Reference table aggregates alone cannot specify that configuration. |

The collected PDF date differs from another encountered rendering, as recorded in the [paper index](../papers/README.md). Use the collected equation labels.

## Decisions before each reproduction

| Stage | Required resolution | Evidence to preserve |
| --- | --- | --- |
| Baseline reference | G2017 terminal cost and time-step accuracy | Declared objective, refined curves, approximate digitized markers, and errors |
| Approximation benchmark | BEGV nonlinear solver settings | Source mapping, residuals, grid refinement, and runtime |
| Raw-target reproduction | BC volatility, units, grid, time step, and stationary interpretation | Supplement if found, or explicit reconstruction assumptions and convergence study |
| Quality-target comparison | N2026 small generator and equally informed baseline | Complete configuration, seeds, cost accounting, and reduction results |

Seek an accessible supplement before independently choosing missing inputs. If a supplement remains unavailable, the review must show each reconstruction choice and its impact. Numerical matches, qualitative reconstructions, and additional experiments receive separate status labels. Both X and Y receive attribution throughout the report.
