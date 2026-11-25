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

## Interrupted packaging and remaining work

The execution environment became unavailable after the full source run and during the separate built-wheel experiment and artifact upload. The code, effective input files, full target-curve CSV and four figures were recovered through already uploaded Git objects. The complete path CSV, full JSON summary and timings were not uploaded before the disconnect.

The separate wheel run reported seven completed case/strength combinations; its final completion and full-output comparison could not be verified. The remaining work is to recover or regenerate those missing files, reconcile every path and interval with per-flow accounting, and compare the complete source and wheel exports. This is intentionally recorded as incomplete, and the PR remains a draft.

The earlier result packs and pinned papers are inherited unchanged from the base Git tree. No claim is made that the uncompleted final independent reconciliation ran.

## Observed source-run accuracy

Maximum per-policy matching error was 0.000096888 service fraction. Maximum pair mismatch was 0.000157191, rising to 0.000157414 under fixed-target HJB time refinement. Both remain below the 0.0002 pair tolerance. Maximum service changes were 2.20e-8 from forward maximum-step halving and 1.33e-5 from doubling HJB steps. Maximum economic change under HJB refinement was 0.000568 currency, initial quote change 0.000857 currency per asset, fine dual residual 1.00e-11, and fine forward mass error 8.89e-16.

At strength 20 and 15% attained quality service, expected economic value was 0.447051 for raw versus 0.934427 for quality. The final paired economic mean was 0.491079 with interval [0.056637, 0.925521]. Paired net PnL had interval [-0.017121, 0.830179], which includes zero. Equal costs recovered identical policies. The overestimated-cost case retained a negative paired economic estimate and an interval containing zero.

Matching is over declared policy families, not a global constrained optimization proof. It does not equate inventory exposure, statewise service dispersion, or construction-penalty normalization. Cost-error calibration uses actual synthetic reference weights offline. Confidence intervals are marginal across dependent cases; the pilot-derived precision target is not guaranteed in final samples.
