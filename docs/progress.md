# Project progress

## Current checkpoint

The [planning PR #1](https://github.com/dudegladiator/mtp/pull/1) is merged. Week 1 implementation is prepared for review on 22 November 2026. It contains the model contract, four-paper source audit, static quote optimizer, and exported pricing curves. See [Week 1 review evidence](week-01-review.md). Published numerical-figure reproduction is pending.

## Milestones

| Milestone | Status | PR / evidence | Review outcome |
| --- | --- | --- | --- |
| Plan and paper collection | Merged | [PR #1](https://github.com/dudegladiator/mtp/pull/1) | Accepted |
| Week 1. Foundations and source audit | Proposed | [Review evidence](week-01-review.md) | Pending |
| Week 2. Event engine and accounting | Pending | | |
| Week 3. Inventory control | Pending | | |
| Week 4. Baseline verification | Pending | | |
| Week 5. Quadratic approximation | Pending | | |
| Week 6. Two-bond benchmark | Pending | | |
| Week 7. Raw service target | Pending | | |
| Week 8. Reproduction and heterogeneity | Pending | | |
| Week 9. Quality-adjusted target | Pending | | |
| Week 10. Comparison and robustness | Pending | | |
| Week 11. Streamlit, report, and MTP-2 proposal | Pending | | |
| Week 12. Final verification and presentation | Pending | | |

## Open research items

- Confirm G2017's numerical terminal cost and declare BEGV2021's solver tolerances before exact matching.
- Resolve BC2026's missing volatility, unit normalization, grid/time step, and stationary-policy interpretation.
- Locate a complete generator for N2026's larger synthetic universe, or document an independently specified small reconstruction.
- Establish numerical and statistical accuracy using pilot experiments.
- Check the novelty and feasibility of an uncertainty-aware MTP-2 extension.

## Next review

Review Week 1's sign conventions, derivation, independent optimization checks, plot exports, and source gaps. Streamlit is deferred to Week 11 as agreed. Start Week 2 after the Week 1 review and merge.
