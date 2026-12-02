# Research demonstration verification

Implementation base: `ab7328798b8c0bb6e624450c6059f7054a4aaafa`, the merged matched-service study. The presentation consumes the existing model code and saved evidence. Historical result packs retain their original bytes and source fingerprints.

## Shared-model backend and saved evidence

The new demonstration backend reuses scenario loading, both control solvers, one shared tape, the existing simulation/accounting, quote exports and source hashing. It uses a bounded 11-state default scenario with 140 realized RFQs on seed 2026. Preferred raw and quality construction targets are equal, but attained service is not calibrated in this illustrative replay.

The backend tests first failed because `mtp.demo` was absent. After implementation, its 18 focused tests passed, including deterministic replay, shared requests, accounting, common zero-strength scoring, unit-weight/zero-strength reductions, parameter changes and workload limits.

The saved-results tests first failed because `mtp.research_results` was absent. Its nine focused tests then passed, covering all twelve saved studies, actual matched values, physical/per-flow tradeoffs, retained excluded points and artifact-download boundaries.

The combined authoritative command passed all 27 tests:

```bash
.venv/bin/python -B -m pytest -q -p no:cacheprovider tests/test_demo.py tests/test_research_results.py
```

Ruff lint and formatting passed for these modules and tests. The default backend result serializes with `allow_nan=False`. It contains effective inputs, applied controls, separate construction targets, shared tape, per-policy ledgers, initial quote curves, common scores and source fingerprint.

An independent source review found no actionable backend or saved-result defect. The review traced shared tape ownership, actual versus supplied costs, common scoring, solver rate bounds, immutable consumers, exclusion preservation and download paths.

## Report and proposal review

An independent scientific review checked 41 displayed six-decimal results against saved JSON, the source-reconstruction counts/status, and the cited primary literature. Two wording clarifications were applied: the raw service metric counts filled volume equally rather than monotonically rewarding it, and policy construction uses the supplied-cost HJB while actual accounting charges generating costs.

The MTP-2 proposal records existing robust/partial-information work, non-oracle calibration, inference over independent estimation datasets, and the upper-corner identity for fixed policies under box cost ambiguity. It does not claim a new robust HJB or implemented MTP-2 results.

## Static fallback and speaking route

The [guide](../demo-guide.md) includes an executable export for [the illustrative replay](../images/demo-replay.png), generated from the shared backend and visually inspected. Existing research figures provide the statistical and source-reconstruction fallback. The guide's thirteen-minute route is a speaking-time budget; it is not a measured human rehearsal.

## Streamlit behavior and review fixes

The app has four views: research overview, static quote lab, deterministic RFQ replay and the twelve saved research packs. Its replay cache includes every exposed parameter, configuration bytes and model-source fingerprint. Changing inputs leaves the applied run intact until Run. Playback reads stored ledger prefixes; the complete outcome table is separately labelled.

The first 20 AppTest cases failed with the app absent and passed after implementation. Review then added four reproducing failures: the minimum target allowed an invalid zero, a legitimate empty saved CSV raised `EmptyDataError`, and manual Next/Previous during playback also auto-advanced the fragment. The target now starts at 0.01, empty data is reported explicitly, and manual steps pause playback. Independent integration review found one further edge: Previous remained disabled after starting playback at event zero. A Reset/Play/Previous regression failed before a one-line control-state fix.

All 25 UI tests passed in 22.42 seconds, including actual models and all twelve saved packs, pending controls, unchanged applied bundles, policy switches, cursor prefixes, playback stopping, input boundaries, empty CSVs and neutral/adverse evidence. These tests do not mock the solver or saved research data.

```bash
uv sync --locked
uv run --locked python -B -m pytest -q -p no:cacheprovider tests/test_app.py
uv run --locked ruff check --no-cache src tests app.py
uv run --locked ruff format --check src tests app.py
```

The locked environment uses Python 3.12.14, NumPy 2.5.5, SciPy 1.18.1, Matplotlib 3.11.2, pandas 3.1.1 and Streamlit 1.67.0. Streamlit and pandas are declared direct dependencies. Ruff lint passes, and all 78 Python files pass formatting.

The final full-suite command, after all review fixes, passed **346 tests in 327.62 seconds**:

```bash
uv run --locked python -B -u -m pytest -q -p no:cacheprovider
```

## Package and evidence integrity

```bash
uv build --offline --out-dir /tmp/mtp-dist
```

Both the source distribution and wheel built successfully. All 38 Python modules in the wheel matched the source bytes. The extracted wheel ran the actual default replay, serialized its result without nonfinite JSON values and loaded all twelve saved studies using the checkout's explicit data root. The wheel contains the model package; the documented app launch uses the repository, including its configuration and saved evidence.

All 122 historical files under `results/` and `papers/` match the merged base byte for byte. No historical experiment was rerun or silently relabelled. Relative links in the delivery documents were checked against local files.

## Live browser walkthrough

The app ran on a real local Streamlit server with Chromium 151. Browser requests to external hosts were blocked throughout; none were attempted. The desktop viewport was 1440 × 1000, and the mobile overview was checked at 390 × 844. The walkthrough produced no browser page errors or Streamlit exception elements.

The browser checks covered quote controls and a curve CSV download; a full applied-run JSON download with seed 2026 and three ledgers; a three-row visible ledger CSV at event two; pending seed changes, policy switching, repeated timed playback ticks, Pause stability, Previous, Reset and explicit rerun with seed 2027. They also exercised equal-cost and overestimated-cost evidence, downloaded the adverse filtered CSV and opened the legitimate empty source-comparison CSV in the two-bond pack. The mobile document width was 390 pixels, matching the viewport without document overflow. Desktop interactions have broader coverage than the mobile overview check.

The automated technical route took approximately half a minute on this host. It is navigation verification, not a narrated presentation or a solver benchmark. The [guide](../demo-guide.md) gives the human speaking route. Captured views are available for [desktop overview](../images/research-demo-desktop.png), [replay](../images/research-demo-replay.png), [adverse evidence](../images/research-demo-evidence.png) and [mobile overview](../images/research-demo-mobile.png).

A spoken rehearsal on the actual presentation laptop remains a human presentation step.

## Follow-up interface fixes

Final review found two small presentation issues. The quote-offset slider stopped at 3 even when valid inputs produced an optimum of 10. Its range now expands with the analytic optimum, and the plotted curve uses the same range. The default view keeps its original scale. A regression selects the optimum at alpha -2 and beta 0.2, checks its revenue, then narrows the range and verifies that the selected offset remains valid.

The overview also linked the new report on `main` before that file was merged. The redundant link was removed; the existing Research report button serves the local report directly. Its regression checks that the local download remains available without the unmerged main-branch link.

Both regressions failed before the fixes: two failed and 25 were deselected in 5.26 seconds. After the fixes, both passed in 5.43 seconds:

```bash
uv run --locked python -B -m pytest -q -p no:cacheprovider tests/test_app.py -k 'unmerged_main_branch_link or quote_offset_can_reach'
```

The final full suite passed all 348 tests, including 27 UI cases, in 505.37 seconds on Python 3.12.16 with the locked dependencies. Ruff lint passed and all 78 Python files passed formatting. The source distribution and wheel built successfully, and the 38 packaged Python modules matched their source bytes. Only the app, its regression tests and this verification record changed; the other 266 files, including the historical evidence, retained their bytes.
