# Twelve-week MTP-1 plan

## Goal and assumptions

Build and explain a reproducible study of inventory-aware RFQ quoting, raw hit-ratio targeting, and quality-adjusted targeting. The final submission will contain mathematical derivations, verified implementations, a comparison study, a report, and a Streamlit demonstration.

The planning assumption is approximately 15 to 20 hours of project work per week. Weeks start after the preceding review and merge. Weekly evidence consists of mathematical notes, tests, tables, and exported plots. Streamlit integration starts in Week 11, followed by presentation verification in Week 12. Harsh can revise the workload and scope during review.

The core scope is one bond, two synthetic flow types, and three request sizes. A two-bond numerical benchmark is included in Week 6. Larger portfolios and joint acquisition-and-quoting control are possible continuations after the core results have been evaluated.

## Research sequence

| Reference | Project role |
| --- | --- |
| G2017 | Derive the inventory-penalty formulation and reduced control problem. |
| BEGV2021 | Implement the quadratic approximation and check a small multi-asset case. |
| BC2026 | Main X model with a raw, size-weighted service target. |
| N2026 | Y extension with residual-flow-quality weights. |

The exact PDFs and section locators are in the [paper index](../papers/README.md). These references identify the origin of the methods. Our work includes implementation, independent verification, comparison, and any explicitly documented additional analysis. BC2026 and N2026 are research preprints in the collected records.

## Weekly review contract

Open one PR for each week, with a descriptive title and a branch such as `week-01-model-foundations`. Start it from the merged default branch. The PR should contain a coherent, reviewable milestone and the evidence specified below. Harsh reviews, requests changes, and merges. Record the merge and feedback in [progress](progress.md) before starting the next week.

For each weekly PR, provide the research question, changed files, derivation or source locators, commands run, observed results, uncertainty or reproduction gaps, and a short explanation Harsh can use in discussion. Review feedback can revise a later milestone. Record a scope revision in the same documents so the repository remains the current project record.

## Weekly overview

| Week | Focus | Main deliverable | Review evidence |
| --- | --- | --- | --- |
| 1 | Model contract and reproducibility audit | Notation, units, paper targets, environment, static quote calculation | Explain a single quote and its fill probability |
| 2 | RFQ simulation and accounting | Deterministic event replay and policy interface | Watch requests, fills, inventory, and cash evolve |
| 3 | Inventory-aware numerical control | Single-bond grid reference solver | Change inventory and inspect bid/ask behavior |
| 4 | Baseline validation | G2017 results and Monte Carlo/forward-law agreement | Replay a fixed baseline scenario |
| 5 | Quadratic approximation | BEGV approximation and accuracy study | Overlay numerical and approximate quote curves |
| 6 | Two-bond benchmark | Correlation-aware reference and approximation comparison | Show how one inventory affects another bond's quote |
| 7 | Raw hit-ratio targeting | BC2026 target penalty and scalar dual solve | Change target and penalty strength |
| 8 | Raw-target reproduction and limitation study | BC2026 plots and controlled heterogeneous-flow experiments | Show the profit/service/flow-cost trade-off |
| 9 | Quality-adjusted targeting | N2026 weighted target and reduction checks | Compare service allocation across flows |
| 10 | Matched comparisons and robustness | Main comparison dataset and error analysis | Explore attained-service frontiers |
| 11 | Streamlit integration, synthesis, and MTP-2 direction | Final demo, report draft, and reproducible result pack | Rehearse results and explain limitations |
| 12 | Final review and presentation | Verified release candidate, slides, and demo guide | Full presentation with offline fallback |

## Week 1. Model contract and source audit

Read G2017's inventory-penalty model, BC2026's setup and numerical section, and N2026's relation-to-literature section. Write a common notation and units table covering reference price, dealer-side bid/ask offsets, inventory, notional, cash, covariance, RFQ opportunities, fills, and residual-cost proxy.

Create a source-to-result checklist. For each proposed reproduction, identify the PDF version, printed section/equation or figure, parameters, normalization, boundary treatment, numerical scheme, and available reference values. Audit BC2026's volatility normalization, inventory spacing, time step, and interpretation of stationary plots. Record unresolved inputs and what must be confirmed or chosen independently before reproduction.

Set up a minimal Python project with dependencies, a lock or equivalent reproducible environment record, and documented local commands. Derive and implement a static logistic-fill quote optimizer for zero inventory risk and flow costs. Compare its result with an independently evaluated numerical objective. Export the quote/fill-probability plot and its CSV data.

**Acceptance evidence**

- A source audit covers all four core papers and identifies implementable reproduction targets.
- Sign conventions and dimensions are explicit. Cash changes and inventory directions are explained using one hand-worked RFQ.
- The static optimum satisfies the numerical first-order check and matches an independent optimization within a documented tolerance.
- A fresh environment can run the checks and regenerate the plot, CSV, and JSON summary using the documented commands.

## Week 2. Synthetic event engine and accounting

Implement a reusable RFQ event tape with opportunity time, side, size, flow type, price innovations, and independent uniform draws for execution. Use Poisson opportunity arrivals and the selected reference-price process. Policies consume only information available at each quote time.

Implement a fixed-spread baseline, inventory and cash updates, hard inventory limits, terminal marking/liquidation conventions, and event-log exports. The same opportunity tape can be replayed through different policies. Begin with a small, inspectable configuration.

**Acceptance evidence**

- Hand-worked buy, sell, reject, and end-of-horizon examples agree with the ledger.
- The same configuration and seed reproduce the same tape and results.
- Opportunity and fill counts remain separate. An inventory-blocked RFQ remains an opportunity in the service denominator.
- A short event log and exported plots show price, quotes, fill decisions, inventory, and cumulative profit.

## Week 3. Inventory-aware control

Derive the reduced single-bond HJB from the chosen inventory-penalty objective. Implement a finite inventory-grid reference solver and quote extraction with an explicit terminal condition. Explain the numerical boundary rule and how it matches simulator execution.

Use the selected G2017 formulation as the foundation. Evaluate quotes over time and inventory, and compare against the fixed-spread policy on the same events.

**Acceptance evidence**

- The derivation connects the objective, state changes, Hamiltonian, and optimal quote.
- Symmetric parameters give the expected bid/ask symmetry. Inventory skew has the expected sign.
- Time-step, inventory-domain, and quote-optimization checks establish a stable numerical reference.
- Reported results distinguish numerical approximation from analytical identities.

## Week 4. Baseline verification and first research checkpoint

Reproduce selected G2017 baseline behavior using its documented setup where inputs are available. Keep a separately labelled harmonized RFQ experiment for comparisons across papers.

For a fixed policy, propagate the inventory distribution with the forward equation and compare expected statistics with Monte Carlo estimates. Inspect baseline profitability, inventory exposure, fill rates, and terminal effects. Finish the first short research write-up and explain the model's assumptions.

**Acceptance evidence**

- Reproduction status records numerical matches, qualitative matches, and any unresolved inputs separately.
- Monte Carlo uncertainty is reported and forward-equation results agree within the resulting accuracy.
- The simulator's cash-plus-marked-inventory accounting reconciles with reported profit components.
- A five-minute baseline presentation can be delivered from the repository.

## Week 5. Quadratic approximation

Derive the quadratic value approximation in the compatible BEGV2021 formulation. Implement its coefficient equations and quote map. Compare the approximation with the Week 3 reference across inventory and time. Measure quote errors, objective differences, and solve time on the same machine.

**Acceptance evidence**

- Matrix/scalar dimensions and curvature signs are checked.
- Numerical and approximate policies share parameters and inventory conventions.
- Error plots cover the edges of the inventory range and the terminal region.
- The presentation shows where the approximation is accurate and where it needs care.

## Week 6. Two-bond benchmark

Implement a small two-bond numerical reference and the matching quadratic approximation. Use the BEGV2021 Section 6 configuration as a source target, subject to the Week 1 audit. Keep its reproduction units separate from the common RFQ scenario.

Vary correlation and inspect cross-inventory quote effects. Bound the grid and timing cost so the benchmark remains usable during review. High-dimensional portfolio claims would require additional evidence.

**Acceptance evidence**

- Diagonal covariance and independent opportunities recover the corresponding separable case.
- Source-based figures and quote surfaces are compared where feasible.
- Report accuracy and runtime for the selected two-bond problem.
- Exported quote curves show variations in the second inventory and correlation.

## Week 7. Raw hit-ratio target

Implement BC2026's size-weighted instantaneous target penalty and scalar dual solve. Extend the numerical reference and the compatible approximation. Derive the dual first-order condition and verify its residual over the evaluated states.

**Acceptance evidence**

- Zero target-penalty weight recovers the matching risk-only model.
- The scalar solve agrees with a direct quote-space optimization for selected small states.
- Report attained expected service, realized service, and the target parameter as separate quantities.
- Saved target and penalty sweeps expose the resulting changes in quotes and risk.

## Week 8. Raw-target reproduction and flow heterogeneity

Reproduce BC2026's single-bond quote, hit-ratio, dual-variable, and penalty-sensitivity examples. Target its Figures 1 to 5, subject to source-audit findings. Compare its numerical reference with the approximation variants that fit the implemented scope.

Introduce two synthetic flow types with different residual-cost proxies. Evaluate the raw-target policy in this environment and also implement an equally informed raw-target baseline. Keep the new heterogeneity experiment explicitly labelled as our controlled study.

**Acceptance evidence**

- The reproduction checklist links every comparison to a source version and configuration.
- The heterogeneity experiment documents its data-generating assumptions and cost accounting.
- Results explain when a raw service objective becomes costly and when the effect is small.
- A research checkpoint confirms that the quality extension and final comparison remain feasible.

## Week 9. Quality-adjusted target

Implement the selected N2026 weighted service objective and scalar dual equation. Derive its reduction to the raw-target model. Start with one bond and two flow types, using known synthetic flow costs.

Reconstruct the mechanism with a fully specified small scenario. Exact reproduction of N2026's larger tables depends on recovering its complete generator and parameters. If that information remains unavailable, publish the independently specified scenario and label its status in the report.

**Acceptance evidence**

- Equal quality weights recover the matching raw-target policy; zero target penalty recovers the corresponding risk-and-cost policy.
- Direct optimization validates selected scalar-dual solutions.
- Flow-level results explain quote shifts and service allocation.
- A single scenario can be replayed under raw and quality-adjusted policies.

## Week 10. Main comparison and sensitivity study

Run the policy matrix in the simulation design. Compare profit and inventory risk at matched attained service over the overlapping feasible range. Hold information about drift and residual costs constant when isolating the effect of target weighting. Add separate ablations for those information inputs.

Vary flow-cost separation, service strength, volatility, order-size mix, and estimation errors using a compact experiment matrix. Use pilot variance estimates to choose Monte Carlo counts. Save all configurations, seeds, metrics, and solver diagnostics.

**Acceptance evidence**

- Confidence intervals use independent paths as the sampling unit. Paired policy differences use shared event tapes.
- Frontier matching reports the interpolation or target-search method and excludes extrapolation.
- Sensitivity results include neutral or adverse outcomes.
- Tables and report figures can be regenerated from the saved result pack.

## Week 11. Streamlit integration, synthesis, and MTP-2 proposal

Build the final Streamlit presentation using the verified model functions and saved results from Weeks 1 to 10. Add deterministic RFQ replay, parameter controls, source labels, and figure/table downloads. Keep batch research runs outside the app. Complete the report draft, paper-comparison table, derivations, results, and limitations. Resolve open review findings and identify a focused MTP-2 question.

The working MTP-2 candidate is uncertainty-aware quality targeting. Review the robust market-making literature before making a novelty claim. Define the additional mathematical problem, relevant baselines, and the smallest feasibility experiment. Preserve alternative directions if the candidate is already covered.

**Acceptance evidence**

- Every central claim points to a derivation, source, or reproducible experiment.
- The Streamlit app uses the shared implementation and reproduces the saved scenarios, with static exports available for presentation.
- The report identifies reproduced methods, our implementations, and our additional analysis.
- The MTP-2 proposal specifies what remains unresolved and its relationship to existing work.
- The full results presentation has been rehearsed once and timed.

## Week 12. Final verification and presentation

Run the final checks from the documented environment, inspect the generated tables and figures, and complete the thesis/report and slides. Rehearse the professor-facing demonstration and questions using the saved scenarios.

Prepare a small deterministic live example and precomputed batch results. Export the key figures and a short recording so the presentation can continue offline. Create the final weekly PR for Harsh's review.

**Acceptance evidence**

- The final result pack records configuration, seed set, source versions, and code revision.
- The presentation works locally without internet access and has static exports.
- Report text, figures, and the live demonstration agree.
- Remaining gaps are documented with their impact on conclusions.

## Scope decisions and recovery

| Finding | Response |
| --- | --- |
| A paper parameter or generator is unavailable | Record the gap, seek an accessible supplement, and agree on a declared independent configuration during review. |
| A numerical result disagrees with the paper | Check units, signs, boundary rules, objective, and solver refinement. Preserve the discrepancy and evidence in the weekly review. |
| A two-bond reference becomes too expensive | Reduce the benchmark grid after a convergence study and document the accuracy/runtime trade-off. |
| Approximation error is large | Use the numerical reference in that region and report the observed limitation. |
| The quality policy provides little benefit | Report the relevant regime and investigate which assumptions explain the result. |
| The schedule slips | Review scope at Weeks 4 and 8. Prioritize the one-bond study, verification, report, and presentation; discuss larger sweeps and portfolio scale at that review. |

## Final deliverables

- A version-pinned paper collection and reading map.
- Mathematical notes for the selected model chain and numerical methods.
- A reproducible simulator, reference solvers, approximation methods, and targeted policies.
- A source-based reproduction ledger and a controlled comparison dataset.
- A Streamlit presentation with deterministic replay and precomputed research results.
- A report, slides, demo guide, and a scoped MTP-2 proposal.
