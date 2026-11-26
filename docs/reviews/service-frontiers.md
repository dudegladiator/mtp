# Matched-service study verification

Verified against merged PR #10 (`608d5ef22b34445e197305d990e2582ad6552dad`) on 26 November 2026. See [the method](../service-frontiers.md) for the comparison contract and offline calibration assumptions.

## Completed verification

```bash
.venv/bin/python -B -m pytest -q
.venv/bin/ruff check src tests
.venv/bin/ruff format --check src tests
uv build --offline --no-build-isolation --python /opt/codex/runtimes/codex-primary-runtime/dependencies/python/bin/python --out-dir /tmp/mtp-frontier-dist
.venv/bin/python -B -m mtp.cli.compare_frontiers --output-dir /tmp/mtp-frontier-initial
```

- 293 tests passed in 295.14 seconds, including seven new cases; warnings are treated as errors.
- Ruff lint and all 71 Python format checks passed.
- Source distribution and wheel built with the existing offline runtime tools. No dependencies or lockfile entries changed.
- All 36 Python modules in the built wheel matched the reviewed source bytes.
- The complete source experiment finished all eight case/strength combinations and twelve service matches. It produced 262 sweep/search target evaluations and 7,404 pilot/validation path-policy rows.
- All four source figures were visually inspected for units, matching, economic uncertainty, flow service and numerical accuracy.
- After recovery, a separate JavaScript audit fetched all 262 curve rows from GitHub and reconciled requested/filled volume, physical and weighted service, actual flow costs, spread/price/terminal PnL components, inventory risk and economic scores. Construction and reference weights matched their declared cost formulas across all eight case/strength combinations.
- The draft PR's 20 file SHAs were checked against the recovered Git objects; its source and test blobs match those that passed the suite before the environment disconnected.
- Source fingerprint: `5dc693616a8ec9f52be77e197e75651425c79f84ff357551e7b177bdf89b08a6`.

The core tests initially failed because `mtp.service_frontier` was absent. The command fixture independently failed because `mtp.cli.compare_frontiers` was absent. Further failing cases covered invalid tolerance even when all requested services lie outside the overlap and missing observed precision reporting. Tests also cover non-monotone first-crossing calibration, flat families, no extrapolation, smallest sufficient pilot budgets, explicit caps, disjoint pilot/final seeds, identical unit-weight policies, actual versus estimated costs, and deterministic small-fixture exports.

## Completed recovery and independent validation

The earlier environment disconnected before the complete path CSV, JSON summary and timings were uploaded. This review regenerated all ten exports using `uv sync --locked`, then completed the same full experiment from an installed wheel outside the checkout. All nine deterministic exports match byte for byte; only timings are excluded. The seven previously preserved files retain their committed bytes.

The final checks used Python 3.12.14, NumPy 2.5.5, SciPy 1.18.1 and Matplotlib 3.11.2. All 17 dependencies applicable to Linux match `uv.lock`; the Windows-only dependency is inapplicable. The available primary runtime was not used as the final experiment environment.

```bash
uv sync --locked
uv run --locked python -B -m pytest -q -p no:cacheprovider
uv run --locked python -B -m pytest -q -p no:cacheprovider tests/test_frontier_results.py
uv run --locked ruff check --no-cache src tests
uv run --locked ruff format --check src tests
uv run --locked python -B -m mtp.cli.compare_frontiers --output-dir ../mtp-review-runs/source
```

The existing 293-test suite passed in 295.47 seconds. The new saved-evidence regression was added after that suite had collected its tests: it first failed on the missing `summary.json`, then passed in 0.87 seconds after regeneration. Thus all 294 collected tests were verified across those two runs. Ruff lint and all 72 Python formatting checks passed. Source distribution and wheel builds passed; all 36 wheel modules match the tested source bytes.

The installed-wheel command used explicit configuration and study paths, a separate output directory, and the same locked dependency environment. The imported `mtp` path was checked to resolve to the installed wheel, outside the checkout.

A separate audit that does not call model functions reconciled all 7,404 path-policy rows, 262 target evaluations and twelve matched pairs. It recomputed actual per-flow costs, weighted and physical volumes, PnL attribution, inventory risk, pilot variances, the smallest sufficient projected budgets, final seed pairs, per-policy intervals, paired intervals and undefined-ratio counts. The maximum arithmetic difference was 4.44e-12. Pilot and final seeds remain disjoint. All final budgets remain fixed at their pilot-selected counts.

The underestimation case's forward economic difference remains outside its marginal interval, and observed interval half-widths still reach 0.591551 despite the 0.5 pilot projection target. Neither result was suppressed or used to increase the final path count. Earlier result packs and all four pinned PDFs remain unchanged in the base Git tree.

## Observed source-run accuracy

Maximum per-policy matching error was 0.000096888 service fraction. Maximum pair mismatch was 0.000157191, rising to 0.000157414 under fixed-target HJB time refinement. Both remain below the 0.0002 pair tolerance. Maximum service changes were 2.20e-8 from forward maximum-step halving and 1.33e-5 from doubling HJB steps. Maximum economic change under HJB refinement was 0.000568 currency, initial quote change 0.000857 currency per asset, fine dual residual 1.00e-11, and fine forward mass error 8.89e-16.

At strength 20 and 15% attained quality service, expected economic value was 0.447051 for raw versus 0.934427 for quality. The final paired economic mean was 0.491079 with interval [0.056637, 0.925521]. Paired net PnL had interval [-0.017121, 0.830179], which includes zero. Equal costs recovered identical policies. The overestimated-cost case retained a negative paired economic estimate and an interval containing zero.

Matching is over declared policy families, not a global constrained optimization proof. It does not equate inventory exposure, statewise service dispersion, or construction-penalty normalization. Cost-error calibration uses actual synthetic reference weights offline. Confidence intervals are marginal across dependent cases; the pilot-derived precision target is not guaranteed in final samples.

## Full pull request review

The review follows construction, forward calibration, pilot budgeting, final paired replay, numerical refinement and exports. Both production modules and their callers were read in full. Before this change, fixed preferred targets delivered different attained service; this command adds a separate matched comparison without changing existing model implementations or commands.

| Finding | Severity | Resolution |
| --- | --- | --- |
| The original pack omitted path samples, full summaries and timings, preventing independent interval reconciliation and full package reproduction | High | Fixed: complete locked source/wheel runs, independent reconciliation and a failing-then-passing saved-evidence regression |
| The root README still describes matched comparisons as unimplemented | Low | Corrected the current-status paragraph |

No additional correctness defect was confirmed in the reviewed matching, scoring or pairing paths. First-crossing calibration does not assume global monotonicity. Reference weights remain fixed within a pair, actual cash costs are separate from estimates, and final samples exclude the pilot. Numerical refinement and statistical precision are reported separately. The offline use of actual synthetic costs and the differences in construction-penalty normalization remain explicit limitations.

| Test layer | File | What the assertions exercise |
| --- | --- | --- |
| Calibration and scoring | `tests/test_service_frontier.py` | Common reference service, zero evaluation penalty, construction-target retention, non-monotone crossings, flat families and excluded targets |
| Sampling design | `tests/test_service_frontier.py` | Smallest sufficient projected budget, explicit caps, disjoint pilot/final seeds and observed precision |
| Accounting and controls | `tests/test_service_frontier.py` | Equal-cost policy identity, actual versus estimated costs, flow totals and common reference weights |
| Command integration | `tests/cli/test_frontier_study.py` | Complete small-fixture exports, excluded-point retention, deterministic reruns and preservation of prior output on invalid precision |
| Saved evidence | `tests/test_frontier_results.py` | Required result files, duplicate/missing pairs, pilot/final separation, actual path costs, PnL and final paired intervals |

| Repository convention | Status | Evidence |
| --- | --- | --- |
| Domain-named model code and separate command orchestration | Met | `service_frontier.py` and `cli/compare_frontiers.py` |
| Tests organized by responsibility | Met | Core and command tests are separate |
| Small dependency scope and existing conventions | Met | No new dependencies or shared-model changes; Ruff lint and all 72 format checks passed during this review |
| Reproducible research outputs and honest source attribution | Met | Complete inputs/data, full source/wheel reproduction, independent accounting and intervals, and explicit synthetic limitations |

The security review checked local input/output paths, validation, credential use and shared state. The new command introduces no network calls, credentials, permission bypass or cross-user state. Computation and rendering finish before export writes. The bounded offline research workflow does not require a new cache, policy hierarchy or public API abstraction.

No blocking review finding remains. The source and test changes are limited to this study; the final recovery adds evidence validation and corrects status documentation without changing the policy calculations.
