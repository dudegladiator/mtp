# Implementation status

The target is a complete, reproducible MTP research system with paper reproductions, RFQ simulation, policy comparisons, and a final professor-facing demonstration. Track progress by working capability and verified research output.

## Current state

The [planning PR #1](https://github.com/dudegladiator/mtp/pull/1) is merged. The [foundations implementation in PR #2](https://github.com/dudegladiator/mtp/pull/2) contains the model contract, source audit, static quote calculation, and exported curves. The code and research artifacts use descriptive names. See [foundations verification](reviews/foundations.md).

The [RFQ simulation implementation in PR #3](https://github.com/dudegladiator/mtp/pull/3) adds seeded opportunities, two baseline policies, reconciled accounting, and an end-to-end export command. Its [verification record](reviews/rfq-simulation.md) and [saved scenario](../results/single-bond/README.md) document the behavior and reproducibility checks.

The inventory-control implementation adds the logistic Hamiltonian with value slopes, a finite-inventory HJB reference, current-state quote extraction, penalized replay objectives, and three-policy exports. Its [derivation](inventory-control.md), [verification record](reviews/inventory-control.md), and [saved experiment](../results/inventory-control/README.md) distinguish the synthetic mechanism from pending source-figure reproductions.

| Capability | Status | Evidence or completion criterion |
| --- | --- | --- |
| Paper collection and source mapping | Available, with documented gaps | [Paper index](../papers/README.md), [source audit](source-audit.md) |
| Static logistic quoting | Implemented and verified | [Derivation](static-quoting.md), tests, [exports](../results/static-quotes/README.md) |
| RFQ event engine and accounting | Implemented and verified | [Model and commands](rfq-simulation.md), repeatable tape, two policy ledgers, and [exports](../results/single-bond/README.md) |
| Inventory-aware reference control | Implemented and verified on a declared synthetic case | Analytic and independent ODE checks, time refinement, hard boundaries, and three-policy replay |
| Baseline validation and G2017 graphical comparison | Implemented with a declared source-input assumption | [Forward/Monte Carlo study](baseline-validation.md), 512 paired seeds, confidence intervals, and 16 Model B circles; terminal cost declared rather than recovered |
| Single-bond quadratic approximation | Implemented and verified | [Derivation and study](quadratic-approximation.md), coefficient identities, quote/value errors, forward objectives, paired replay, and timings |
| Two-bond benchmark | Implemented and verified on bounded two-asset problems | [Covariance reference and matrix approximation](two-bond-benchmark.md), separability, independent equation checks, correlation sweeps, time refinement, and 24 selected BEGV graphical markers |
| Raw hit-ratio targeting | Implemented and verified | [Exact dual, target-aware HJB, quadratic refinement, common-objective forward/replay comparisons](hit-ratio-targeting.md) |
| BC2026 graphical reconstruction | Conditional match under declared assumptions | [28 selected observations, frozen-policy horizon/time checks, and volatility sensitivity](../results/bc-reconstruction/README.md); missing source inputs remain unconfirmed |
| Heterogeneous-flow information comparison | Implemented on a declared synthetic scenario | [Actual versus estimated costs, equally informed baselines, per-flow accounting, paired replay intervals](../results/flow-cost-comparison/README.md) |
| Quality-adjusted targeting | Implemented on a declared synthetic scenario | [Weighted dual, numerical HJB, common scoring, original weighted denominators and reduction checks](quality-targeting.md); [equally informed comparisons](../results/quality-comparison/README.md) |
| Matched-service comparison study | Implemented and tested; full export recovery pending | [Forward-calibrated overlapping service ranges](service-frontiers.md), disjoint pilot/validation seeds, paired economic intervals, time refinement and [compact robustness experiments](../results/service-frontiers/README.md) |
| Final demonstration and research pack | Pending | Shared-code Streamlit app, report, figures, slides, and offline fallback |

The [baseline validation](baseline-validation.md) independently checks replay expectations and adds a source-unit exponential-intensity solver for G2017 Figures 8 and 9. The [saved 512-path study](../results/baseline-validation/README.md) includes confidence intervals, paired differences, PDF marker provenance, and numerical/terminal-cost sensitivities.

## Open research inputs

- G2017's exact numerical terminal cost remains unconfirmed. Zero cost reproduces its selected graphical markers, and terminal sensitivity is recorded. BEGV's Newton tolerances, source grid, time refinement, and graphical extraction uncertainty are now declared in the two-bond benchmark; its Monte Carlo PnL figures remain outside that benchmark.
- BC2026's missing volatility, unit normalization, grid/time step, and stationary-policy interpretation remain unconfirmed. The conditional reconstruction declares these choices and quantifies selected convergence/sensitivity effects.
- Locate a complete generator for N2026's larger synthetic universe, or document an independently specified small reconstruction.
- Extend numerical and statistical accuracy checks when moving outside the saved study regimes.
- Check the novelty and feasibility of an uncertainty-aware MTP-2 extension.

## Next capability

Finish recovery or regeneration of the full matched-service result pack, then integrate the verified models and saved research results into the shared-code Streamlit demonstration. Add deterministic RFQ replay, source/scenario labels, parameter controls and downloads while keeping batch experiments outside the app. Prepare the report draft, comparison tables, derivations and limitations, and check the robust market-making literature before making an MTP-2 novelty claim.

The [matched-service study](service-frontiers.md) holds information constant within each pair, excludes extrapolation, and records target-search, numerical and statistical error separately. Matching an expected service level does not match inventory exposure or statewise service dispersion, and these curves are restricted to the declared target-policy families. See [verification](reviews/service-frontiers.md).

The raw-target reconstruction and information study are documented in [the method](raw-target-studies.md) and [verification record](reviews/raw-target-studies.md). A graphically close reconstruction does not resolve missing source inputs, and several information-effect intervals contain zero at the saved replay budget.
