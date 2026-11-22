# Implementation status

The target is a complete, reproducible MTP research system with paper reproductions, RFQ simulation, policy comparisons, and a final professor-facing demonstration. Track progress by working capability and verified research output.

## Current state

The [planning PR #1](https://github.com/dudegladiator/mtp/pull/1) is merged. The [foundations implementation in PR #2](https://github.com/dudegladiator/mtp/pull/2) contains the model contract, source audit, static quote calculation, and exported curves. The code and research artifacts use descriptive names. See [foundations verification](reviews/foundations.md).

| Capability | Status | Evidence or completion criterion |
| --- | --- | --- |
| Paper collection and source mapping | Available, with documented gaps | [Paper index](../papers/README.md), [source audit](source-audit.md) |
| Static logistic quoting | Implemented and verified | [Derivation](static-quoting.md), tests, [exports](../results/static-quotes/README.md) |
| RFQ event engine and accounting | Pending | Reproducible opportunity tape and reconciled cash/inventory ledger |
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

Implement the seeded RFQ opportunity tape and cash/inventory ledger. The static quote model supplies the first policy. Keep event generation, policy decisions, accounting, and export responsibilities separate so the same implementation supports paper reproductions, batch experiments, and the final demonstration.
