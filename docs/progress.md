# Implementation status

The target is a complete, reproducible MTP research system with paper reproductions, RFQ simulation, policy comparisons, and a final professor-facing demonstration. Track progress by working capability and verified research output.

## Current state

The [planning PR #1](https://github.com/dudegladiator/mtp/pull/1) is merged. The [foundations implementation in PR #2](https://github.com/dudegladiator/mtp/pull/2) contains the model contract, source audit, static quote calculation, and exported curves. The code and research artifacts use descriptive names. See [foundations verification](reviews/foundations.md).

The [RFQ simulation implementation in PR #3](https://github.com/dudegladiator/mtp/pull/3) adds seeded opportunities, two baseline policies, reconciled accounting, and an end-to-end export command. Its [verification record](reviews/rfq-simulation.md) and [saved scenario](../results/single-bond/README.md) document the behavior and reproducibility checks.

| Capability | Status | Evidence or completion criterion |
| --- | --- | --- |
| Paper collection and source mapping | Available, with documented gaps | [Paper index](../papers/README.md), [source audit](source-audit.md) |
| Static logistic quoting | Implemented and verified | [Derivation](static-quoting.md), tests, [exports](../results/static-quotes/README.md) |
| RFQ event engine and accounting | Implemented and verified | [Model and commands](rfq-simulation.md), repeatable tape, two policy ledgers, and [exports](../results/single-bond/README.md) |
| Inventory-aware reference control | Pending | Refined HJB solution and verified quote behavior |
| Baseline reproduction | Pending | Source-based quote comparisons and forward-law/Monte Carlo agreement |
| Quadratic approximation and two-bond case | Pending | Accuracy, covariance effects, and runtime comparisons |
| Raw hit-ratio targeting | Pending | Verified dual solve and BC2026 reproduction or declared reconstruction |
| Heterogeneous-flow and quality targeting | Pending | N2026 mechanism, reduction checks, and equally informed baselines |
| Matched-service comparison study | Pending | Reproducible frontiers, uncertainty, and sensitivity analysis |
| Final demonstration and research pack | Pending | Shared-code Streamlit app, report, figures, slides, and offline fallback |

## Open research inputs

- Confirm G2017's numerical terminal cost and declare BEGV2021's solver tolerances before exact matching.
- Resolve BC2026's missing volatility, unit normalization, grid/time step, and stationary-policy interpretation.
- Locate a complete generator for N2026's larger synthetic universe, or document an independently specified small reconstruction.
- Establish numerical and statistical accuracy through pilot experiments.
- Check the novelty and feasibility of an uncertainty-aware MTP-2 extension.

## Next capability

Implement the single-bond inventory-aware HJB reference and quote extraction. Match its terminal and boundary conventions to the simulator, then compare its behavior and accounting against the fixed and static baselines on shared tapes. Confirm the source-specific terminal cost before claiming the selected G2017 numerical reproduction.
