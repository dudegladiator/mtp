# Simulation and presentation design

## Model contract

Use a dealer-side convention. Positive inventory means the dealer holds bonds. A client sell request executes against the dealer's bid and increases dealer inventory. A client buy request executes against the dealer's ask and decreases it. A positive offset quotes the bid below the reference price or the ask above it.

For an RFQ bucket indexed by bond, flow type, side, and size, let the opportunity intensity be lambda, the size be z, and the fill curve be f(delta). The fill intensity is lambda times f(delta). The initial synthetic fill curve is logistic. Its intercept is dimensionless and its slope has inverse-price units.

Use arithmetic Brownian reference-price dynamics for the initial small scenario. All units, covariance normalization, initial positions, and terminal costs are configuration fields. Express economic results in one documented common price/notional convention. Paper-specific reproduction scenarios keep their original units and conversion notes.

Use the risk-neutral wealth objective with an inventory penalty as the common comparison formulation. Terminal cash, marked inventory, liquidation cost, running inventory penalty, and service penalty are separately reported. A target penalty expresses a preference for service and can penalize deviations on either side of its target.

G2017 introduces the selected inventory-penalty control formulation. BEGV2021 develops computational approximations. BC2026 adds a size-weighted target. N2026 introduces quality weighting. The paper index provides exact source versions and reading locators. [Sources](../papers/README.md)

## Synthetic event engine

Generate an opportunity tape independently of the policy, with timestamps, sides, sizes, flow labels, reference-price innovations, and uniform fill draws. The implemented generator samples a Poisson count and ordered uniform times, an exact construction of the Poisson opportunity process. Price increments use the correct elapsed-time variance through the terminal horizon. Pass the current observable state to a quoting policy. Accept an admissible fill when its saved uniform draw is below that policy's fill probability. See the [implemented simulator](rfq-simulation.md).

Reuse the same opportunity tape, price process, and uniforms across policies within a paired experiment. Repeat with independent path seeds to measure uncertainty. A single replay is an illustration; research conclusions use batches of paths and deterministic forward-law checks where tractable.

Record every opportunity, quote, inventory-limit rejection, fill, cash update, cost, and resulting position. If a hard inventory limit prevents a trade, preserve the original request in the service denominator. The grid solver and simulator must enforce the same boundary convention.

For the first heterogeneous-flow experiment, represent residual adverse selection as an explicit synthetic per-filled-notional cost. Account for it once in the reward/cash ledger. Reference-price drift and Brownian innovations remain separate. An alternative post-trade-price-jump model would require a separate derivation and configuration to avoid charging the same effect twice.

The policy sees configured or estimated flow costs available at quote time. A sensitivity experiment can supply noisy estimates while the event engine uses fixed generating values. Future realized price innovations and fill draws are revealed only after the quote decision.

## Policies and numerical methods

| Policy | Role |
| --- | --- |
| Fixed spread | Inspectable simulator/accounting baseline. |
| Risk-only numerical policy | Small-grid reference for the selected objective. |
| Risk-only quadratic approximation | Assess approximation error and runtime. |
| Raw hit-ratio target | Implement the selected BC2026 formulation. |
| Equally informed raw target | Use the same drift and residual-cost inputs as the quality policy. |
| Quality-adjusted target | Implement the selected N2026 extension. |

Use a finite inventory-grid HJB reference for one bond and a bounded two-bond benchmark. Refinement in time, grid/domain, and quote optimization establishes numerical accuracy. Describe it as a numerical reference. The approximation uses a quadratic inventory value and coefficient equations. Solve target adjustments using a bracketed scalar method, then verify selected states by direct optimization.

Recover risk-only quoting when target strength is zero. Recover raw targeting when quality weights are equal, holding the other inputs fixed. Independently check the logistic quote first-order condition. Validate symmetry, inventory-skew direction, and basic limiting cases.

## Metrics and comparison rules

| Quantity | Definition or reporting rule |
| --- | --- |
| Net economic PnL | Cash plus marked terminal inventory, minus starting marked wealth and declared costs. |
| Inventory exposure | Time-integrated quadratic inventory risk and terminal inventory risk. |
| Raw realized hit ratio | Won RFQ notional divided by received RFQ notional. |
| Quality realized hit ratio | Quality-weighted won notional divided by quality-weighted received notional. |
| Expected instantaneous service | Arrival-rate-weighted fill probability at the current state. |
| Service target | The configured preference parameter in the objective. |
| Objective value | Wealth minus the specified risk and target penalties. |
| Approximation error | Quote differences and achieved-objective differences relative to the refined reference. |
| Numerical cost | Solver and evaluation time, with machine/configuration details. |

Report event-count and size-weighted hit ratios with explicit labels if both are used. For paths with zero opportunity volume, mark the realized ratio undefined and report their frequency. Mean path ratios, ratio of expected volumes, and time-averaged instantaneous service are distinct estimands. Choose and label each comparison explicitly.

Compare service/profit frontiers on an overlapping attained-service range. The same nominal target can yield different achieved service. Use a declared target search or interpolation with uncertainty estimates. Include service by flow type so a weighted aggregate cannot hide lost service to a segment.

When isolating quality weighting, use the same opportunity process, fill curves, drift information, inventory penalty, residual-cost information, and terminal costs for the compared policies. Vary those ingredients separately in ablations. Record synthetic generating values and policy estimates independently.

Choose Monte Carlo path counts from pilot variation and the desired precision. Report paired differences with confidence intervals over independent paths. Keep short live simulations separate from the precomputed comparison dataset.

## Proposed code layout

Introduce directories when the implemented functionality needs them.

| Location | Responsibility |
| --- | --- |
| `src/mtp/` | Model definitions, policies, solvers, event engine, accounting, and metrics. |
| `tests/` | Meaningful mathematical, solver, and accounting checks. |
| `configs/` | Small demo, paper reproductions, and research experiment configurations. |
| `src/mtp/cli/` | Command-line exports and scenario comparisons sharing the core implementation. |
| `results/` | Small reviewable summaries, figures, and run metadata; large raw tapes have an explicit export location. |
| `app.py` | Streamlit entry point consuming the shared implementation. |
| `docs/` | Derivations, reproduction ledger, verification evidence, and report. |

The implementation uses NumPy and SciPy for numerical methods and Matplotlib for export figures. Introduce additional table and UI packages when needed. The working environment is pinned in `uv.lock`. Integrate the final Streamlit demonstration after the models and comparisons are stable, using the same model functions and saved result files as the experiment commands.

## Presentation demonstration

Build the final interactive demonstration from verified calculations, saved experiments, and event logs. Each view below depends on an implemented research capability. The demonstration and batch experiments share the same model code.

| View | User action | What the professor sees | Required capability |
| --- | --- | --- | --- |
| Quote explanation | Change spread and inspect the fill curve | The margin versus execution trade-off | Static quoting |
| RFQ replay | Step, pause, or replay a seeded scenario | Requests, dealer quotes, fills, inventory, and PnL | Event engine and accounting |
| Inventory control | Change inventory and risk penalty | How bid/ask skew responds to risk | Inventory control |
| Approximation comparison | Overlay reference and approximate curves | Accuracy and computational cost | Quadratic approximation |
| Two-bond inventory | Change correlation or the second position | Cross-inventory risk effects | Two-bond benchmark |
| Service target | Change target and penalty strength | Changes in pricing, attained service, and profit | Raw service target |
| Flow quality | Compare the same tape under raw and quality targets | Service allocation and residual-cost effects | Quality target |
| Research results | Select a saved scenario or sensitivity slice | Frontiers, confidence intervals, and reproduction status | Comparison study |

Changing a control edits a pending configuration. A Run button starts the calculation and records the configuration and seed. Clearly show whether a chart comes from a short illustrative run or the saved research batch. Display units and source/scenario attribution beside results. Offer small CSV tables and downloadable figures for discussion.

The replay can use precomputed event paths with a playback cursor. Scientific results come from the event engine and solver, independent of playback speed. Cache repeated small calculations by their complete model configuration. Keep batch solver runs outside the interactive UI and load their result summaries for presentation.

## Final presentation script

The proposed slot is 12 to 15 minutes, followed by questions. Adapt it to the department's actual format during final integration.

1. Explain an RFQ, the dealer's inventory, and the research question using one trade.
2. Show the source-paper progression and identify the implemented objectives.
3. Replay one fixed opportunity tape and explain cash, inventory, and spread capture.
4. Change inventory and show the risk-only policy's quote response.
5. Add the service target and show its economic cost.
6. Introduce flow heterogeneity, then compare raw and quality-adjusted service.
7. Show the batch results at matched attained service, uncertainty, and approximation accuracy.
8. Explain limitations and the proposed MTP-2 question.

Prepare static plots and a short local recording from the same saved scenarios. Keep the paper PDFs, demo configurations, and result pack available offline. Rehearse restarting the app and switching to the static exports.

## Reproducibility record

Each experiment records the code revision, paper version, configuration, units, seed set, environment, solver tolerances, grid/domain, boundary convention, and runtime. Keep expected figure characteristics and observed errors in a reproduction ledger. An independently chosen configuration is labelled as such. Record all transformations between published and common experiment units.

The final report distinguishes numerical reproduction, qualitative reconstruction, and new controlled experiments. Synthetic conclusions apply to the stated model. Empirical claims would require RFQ and markout data plus an estimation design.
