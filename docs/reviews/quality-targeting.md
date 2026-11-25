# Quality-adjusted targeting verification

Verified on 25 November 2026 against merged PR #9 (`49bc4f7fe75333eec286ee37040201969247ef60`) using the locked Python 3.12 environment. The [method](../quality-targeting.md) identifies N2026 equations, scope, units, reductions and scoring conventions.

## Test-first implementation and coverage

The new model and evaluation tests initially failed to collect because `QualityTarget` was absent. Comparison tests then failed because `mtp.quality_comparison` was absent, and the command test independently failed because `mtp.cli.compare_quality` did not exist. A later zero-probability-flow case reproduced a plot failure caused by an undefined flow service ratio; the figure now renders missing data with a no-requests annotation while JSON retains `null`. Implementation followed those failures. The final suite includes 20 new cases relative to the merged base.

| Responsibility | Independent checks and controls |
| --- | --- |
| Weighted scalar dual | Concave optimization in fill probabilities at three strengths; quote/maximum agreement; primal/dual identity; residual, capacity and original weighted denominator |
| Reductions | Exact unit-weight numerical values/quotes; common positive weights equivalent to rescaled raw strength; exact zero-strength risk-only values |
| Weight contract | Fixed named nonnegative weights, all flow names required, positive weighted intensity, invalid/duplicate weights and invalid sensitivities rejected |
| Capacity and cash | Blocked numerator with original denominator; all-blocked analytic penalty; zero-weight flow retains economic rewards and has no direct target subsidy |
| Numerical HJB | Independent forward objective convergence under time refinement; all nine saved cases record 240-to-480 and 480-to-960 comparisons |
| Replay and forward | Analytic two-state weighted reward/penalty check; adaptive quadrature using independent per-mark quote calls; original raw/weighted realized denominators, including undefined ratios |
| Common evaluation | Explicit scoring preserves the entire cash/fill/inventory ledger; policy construction target remains immutable; legacy conflicting `service_target` requests and unverifiable overrides stay rejected |
| Experiment | Known actual costs supplied to every policy; identical RFQ tapes and paired seeds; common objective, zero-strength/unit-weight controls, applied flow subsidies and ratio counts |
| CLI | Repeated deterministic bytes; complete exports; invalid sensitivity rejected without overwriting saved outputs; zero-probability flow renders missing service without converting it to zero |

The raw quadratic closure has not been derived for quality weights and is explicitly rejected for `QualityTarget`. The finite-inventory numerical reference is the implemented weighted control.

## Executed verification

```bash
.venv/bin/python -B -m pytest -q
.venv/bin/ruff check src tests
.venv/bin/ruff format --check src tests
uv build --offline --no-build-isolation --python /opt/codex/runtimes/codex-primary-runtime/dependencies/python/bin/python --out-dir /tmp/mtp-quality-final-dist
.venv/bin/python -B -m mtp.cli.compare_quality
```

- 286 tests passed in 191.56 seconds, with warnings treated as errors.
- Ruff lint passed; all 67 Python files passed format checks.
- Source distribution and wheel built with existing offline runtime build tools and no added dependencies. Build isolation was disabled because the isolated build dependency was not cached.
- The wheel was unpacked into `/tmp/mtp-quality-final-wheel`, and package origin was asserted. The full default study ran from `/tmp/mtp-quality-final-outside` with explicit absolute configuration and study paths. All nine deterministic outputs matched the saved bytes, excluding `timings.json`.
- Saved source fingerprint: `ca479d5f546507c4fa965463813b641e39c6a626bf7ca5adcf979ff58173a5ad`.
- All 93 files in the ten earlier result packs preserve their original bytes and generating fingerprints. All four paper hashes still match the pinned manifest, including N2026 SHA-256 `3138baef98758fe3693caacf80059165896b3f56162bbefc62a0ab2bb9951c37`.
- Per-flow costs, filled volume, spread revenue and denominators reconcile with aggregate forward/path metrics. Numerical data remain unweighted in the cash ledger.
- The four figures were inspected for labels, units, uncertainty, the two service measures, and the distinction between fixed preferences and attained service.

## Observed accuracy and limits

The maximum recorded dual residual is 9.9832e-12; forward mass error is below 8.89e-16. Across all cases, 240-to-480 refinement changes initial quotes by at most 0.000564 currency per asset and aligned values by 0.002142 currency. The next refinement approximately halves quote, service and value differences. These are numerical convergence observations on this chosen bounded lattice.

At sensitivity 3/strength 20, the quality policy has expected net PnL 1.193909 versus -0.626347 for raw targeting, but attained quality service falls from 18.6233% to 15.2813%. Low-flow absolute service also falls, while its share of filled volume rises from 68.64% to 85.68%. The paired common-objective mean is 1.151796 with marginal 95% interval [0.053481, 2.250112]; several other nonzero cases include zero. No matched-service or uniform-improvement claim follows.

The first 32 seeds were a variance pilot, with paired common-objective standard error 0.7033. The fixed 128-path budget has a larger final half-width than that pilot suggested; neither cases nor path counts were increased to obtain significance. Realized path ratios and expected instantaneous service are distinct estimands, with undefined ratios retained explicitly.

The experiment holds cost/drift information constant, uses nonnegative deterministic residual-cost proxies, and omits credit-alpha estimation, style-aware warehousing and the source's larger synthetic universe. Sensitivity changes the weighted denominator as well as service composition. Matched attained-quality comparisons remain separate work.
