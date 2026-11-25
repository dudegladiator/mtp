# Raw hit-ratio targeting verification

Verified on 25 November 2026 against the existing locked Python environment, after recovering the unpublished implementation and comparing it with merged PR #7.

## Scope

Implement BC2026's instantaneous size-weighted raw hit-ratio target for one bond and one aggregate tier: scalar dual control, finite-inventory HJB, quadratic proxy with exact nonlinear dual execution, common-objective forward/replay evaluation, and a reproducible synthetic comparison. The mathematical contract and source attribution are in [hit-ratio-targeting.md](../hit-ratio-targeting.md).

This is mechanism verification and a synthetic experiment. BC2026 source figures remain pending because numerical volatility, normalization, discretization, and stationary-policy details have not been established. Quality-adjusted targeting and controlled heterogeneous-flow studies are not part of this change.

## Test-driven verification

The recovered draft records test-first failures for the absent dual/control modules, target policy and evaluation arguments, and comparison command. Its earlier regressions cover wrapping a target solution as an uncoupled policy, assuming the first bucket is the smallest, and displaying an unmatched baseline construction value alongside targeted values.

The recovered 251-test suite passed before changes. The new three-level refinement check then failed because the CLI exported only one adjacent-level comparison. The CLI now records both 240-to-480 and 480-to-960 refinements (scaled down in the test); value, quote, and service changes approximately halve. A separate three-state analytic check verifies the expectation of squared service deviations, rather than the square of mean service deviation.

| Layer | Independent or invariant checks |
| --- | --- |
| Scalar dual | Direct concave optimization in fill probabilities; primal/dual objective identity; weighted original denominator including blocked marks; sign, all-blocked limit, zero strength, batch/scalar agreement, residual and immutable outputs |
| Inventory HJB | Independent continuous-time integration with direct logistic formulas and a scalar bracketed root; time refinement; exact zero-strength table reduction; all-blocked analytic penalty |
| Quadratic proxy | Independently expanded Hamiltonian and constant-coefficient closure; exact zero-strength coefficients; batched continuation slopes and capacity masks |
| Forward law | Analytic two-state service cost; forward/HJB convergence; baseline evaluated under the same target; wrapper and configuration consistency |
| Replay | Service integral and penalty compared with independent adaptive quadrature using per-mark quotes; unchanged cash accounting; positive opportunity intensity with an empty realized tape; unsupported overrides rejected |
| Experiment | Full exports, repeated byte equality, common objectives, paired samples, reference refinement, zero-strength reduction, all-undefined realized ratios, input validation before writes, and plotting regressions |

## Executed checks

```bash
.venv/bin/python -B -m pytest -q
.venv/bin/ruff check src tests
.venv/bin/ruff format --check src tests
uv build --offline --no-build-isolation --python /opt/codex/runtimes/codex-primary-runtime/dependencies/python/bin/python --out-dir /tmp/mtp-week7-dist
.venv/bin/python -B -m mtp.cli.compare_hit_ratio
```

- 252 tests passed, including all 29 new test cases relative to PR #7.
- Ruff lint passed; all 54 Python files passed format checks.
- Wheel and source distribution built successfully without new dependencies. The isolated offline build could not resolve an uncached setuptools build dependency, so the successful build used the already installed runtime build tools with build isolation disabled.
- The built wheel was unpacked into an isolated temporary directory. Its package origin was asserted, the default study was run outside the source checkout with explicit input paths, and all ten deterministic outputs matched the checked-in files byte for byte. `timings.json` was excluded by design.
- All six earlier experiment packs retain their existing bytes, including their original source fingerprints and measured timings. Their saved provenance continues to identify the revision that generated them; regression tests verify the existing no-target behavior.
- All four research PDF hashes still match the pinned manifest.
- The four new figures were inspected for labels, uncertainty presentation, common-objective comparisons, and the distinction between construction values and achieved payoffs.

## Observed limits

The saved sweep has maximum dual residual 9.9993e-12. Refining 240 to 480 steps changes initial quotes by at most 0.000515 currency per asset unit and values by at most 0.002860 currency. Refining 480 to 960 steps reduces those maxima to 0.000257 and 0.001429. Initial service changes also approximately halve. These differences are convergence evidence rather than certified bounds. The quadratic approximation has individual quote errors up to 0.630644 currency per asset unit over this sweep; its value proxy does not include boundary indicators.

With a preferred target of 30% and strength 20, expected service rises to 23.09%, while expected cash PnL becomes -3.13 currency. Its common penalized objective improves relative to the baseline because the baseline incurs the same declared service penalty. The experiment does not establish a profit improvement or guaranteed target attainment. Full figures, estimands, and uncertainty intervals are in [the result pack](../../results/hit-ratio-comparison/README.md).
