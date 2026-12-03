---
artifact_contract: ce-unified-plan/v1
artifact_readiness: implementation-ready
product_contract_source: ce-plan-bootstrap
execution: code
created: 2026-12-03
---

# Estimation Robustness Frontier - Plan

## Goal Capsule

Add a small, independently specified MTP-1 experiment that measures how matched-service raw and quality-target policies change as the supplied high-flow cost moves away from its fixed true value. The study must identify sampled break-even brackets where the forward quality-minus-raw economic difference changes sign, without claiming a new controller, statistical significance, or an exact threshold outside the evaluated grid.

## Product Contract

### Requirements

- R1: Keep the actual low/high flow costs fixed while sweeping the high-flow cost supplied to policy construction.
- R2: Compare raw and quality-target families at one declared attained reference-quality service, using common actual-cost reference weights and no extrapolation.
- R3: Report net PnL, PnL minus inventory risk, actual flow costs, inventory exposure, raw service, and per-flow service for every matched estimate.
- R4: Report every exact sampled zero and adjacent sign-change bracket in quality-minus-raw forward economics. A linearly interpolated crossing may be shown only as a descriptive sampled estimate.
- R5: Preserve unmatched estimates as exclusions with reasons.
- R6: Export deterministic configuration, JSON, CSV, figure, and timing artifacts in a separate result pack.
- R7: Label the work as an additional synthetic robustness analysis, not a source-paper reproduction or empirical result.

### Scope Boundaries

- No online learning, filtering, robust HJB, random estimation dataset, or novelty claim.
- No changes to the raw or quality-target equations.
- No Monte Carlo confidence interval is inferred from the deterministic forward sweep.
- The existing `results/service-frontiers` pack remains unchanged.

### Success Criteria

- A small CLI fixture reproduces identical deterministic outputs across runs, excluding timings.
- Equal construction weights recover zero raw/quality difference.
- Crossing detection handles exact zeros, multiple sign changes, and no-crossing grids without extrapolation.
- Invalid, duplicate, unordered, or negative estimated costs fail without overwriting an existing output directory.
- The saved full-study summary clearly distinguishes the true cost, supplied estimate, estimation error, sampled bracket, and interpolation caveat.

## Implementation Units

### U1. Forward-only matched-pair API

**Goal:** Reuse the existing service curves and matching contract without forcing pilot/final replay.

**Files:**
- Modify: `src/mtp/service_frontier.py`
- Test: `tests/test_service_frontier.py`

**Approach:** Extract the deterministic curve construction and matching portion used by `compare_frontier` into a public helper. Keep `compare_frontier` behavior and output stable by calling the helper before its existing replay and numerical-validation work.

**Test scenarios:**
- A matched pair uses common scoring weights and preserves separate construction costs.
- An outside-overlap request remains excluded.
- Existing `compare_frontier` tests continue to pass unchanged.

**Execution note:** Start with a failing focused test for the new helper, then perform the smallest extraction.

### U2. Break-even analysis

**Goal:** Summarize sign changes honestly on a sampled estimation grid.

**Files:**
- Create: `src/mtp/estimation_robustness.py`
- Create: `tests/test_estimation_robustness.py`

**Approach:** Accept ordered finite estimate/economic-difference points. Return exact-zero observations and adjacent sign-change brackets, with optional linear interpolation inside each bracket. Never extrapolate and never collapse multiple crossings into one.

**Test scenarios:**
- One sign change returns its bracket and interpolation.
- An exact zero is reported once.
- Multiple sign changes are retained.
- A same-sign grid reports no crossing.
- Invalid, duplicate, or unordered estimates are rejected.

**Execution note:** Implement test-first, including no-crossing and multiple-crossing cases.

### U3. Estimation robustness CLI and fixture

**Goal:** Run the fixed-actual-cost sweep and export a deterministic research pack.

**Files:**
- Create: `src/mtp/cli/compare_estimation_robustness.py`
- Create: `configs/estimation-robustness-study.json`
- Create: `tests/cli/test_estimation_robustness.py`

**Approach:** Build one actual market and one model market per supplied estimate. Match both target families at the declared service, flatten forward outcomes into `sweep.csv`, summarize break-even brackets in `summary.json`, and plot economic differences plus flow allocation against estimation error. Write exports only after all validation and calculation succeed.

**Test scenarios:**
- A small equal-cost fixture exports the declared files and zero difference.
- Deterministic files are byte-identical on rerun, excluding timings.
- Unmatched estimates remain in JSON/CSV with a reason.
- Invalid study input exits cleanly and preserves pre-existing output files.

**Execution note:** Write the CLI integration test before the command.

### U4. Research documentation and presentation integration

**Goal:** Make the additional analysis visible and accurately scoped.

**Files:**
- Modify: `docs/implementation-roadmap.md`
- Modify: `docs/progress.md`
- Create: `docs/estimation-robustness.md`
- Create after the full run: `results/estimation-robustness/README.md`
- Modify after the full run: `README.md`
- Modify after the full run: `docs/research-report.md`
- Modify after the full run: `src/mtp/research_results.py`
- Test after the full run: `tests/test_research_results.py`

**Approach:** Document the question, matching contract, crossing definition, limitations, and exact reproduction command. Register the result pack in the Streamlit evidence catalogue only after its artifacts exist and reconcile.

**Test scenarios:**
- The research catalogue loads the new pack and exposes only known artifacts.
- The report wording does not call the interpolated crossing exact or statistically significant.

**Execution note:** Do not add app/report result claims before the full configured run has produced verified artifacts.

## Verification Contract

- Focused unit and CLI tests for U1-U3.
- Full `pytest -q`.
- `ruff check src tests app.py`.
- `ruff format --check src tests app.py`.
- Full research command run separately if it is long-running, followed by result reconciliation tests and manual figure inspection.

## Definition of Done

- U1-U3 are implemented and locally verified.
- The roadmap and progress documents describe the experiment as pending or complete accurately.
- Full result-pack and Streamlit/report integration occur only after the configured research run and reconciliation succeed.
- No commits or pushes are made without an explicit request.
