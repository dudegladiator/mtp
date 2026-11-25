# Raw-target studies verification

Verified on 25 November 2026 against merged PR #8 (`faeaf2b7971d31808f05e33354a3d1864f155426`) in the locked Python 3.12 environment.

## Scope and regressions

The change adds a conditional BC2026 reconstruction, frozen-policy execution, and a controlled two-flow cost/information comparison. The [method](../raw-target-studies.md) separates published inputs, reconstruction assumptions, actual costs, policy estimates, and common-objective evaluation. Quality weighting and matched-attained-service frontiers are outside this change.

New behavior was tested before implementation. The initial checks failed because the flow-comparison module, stationary wrapper, and study commands were absent. Two additional failures found during integration were reproduced and corrected:

- The published-rate frozen forward law reached its horizon with negative probabilities beyond the existing acceptance tolerance. Frozen controls now propagate their sparse constant generator and additive rewards through a matrix exponential with reward-row scaling. No probability clipping is introduced. A published-rate regression preserves mass to better than 1e-12; independent dense matrix exponentials verify a three-state chain for both targeted and risk-only policies.
- The uncoupled numerical and quadratic forward branches used actual execution costs when extracting quote slopes from a model built with different estimated costs. This changed fill dynamics merely by changing the cost charged in accounting. They now extract quotes using the solution's estimated costs, while rewards use actual costs. Parameterized target/numerical/quadratic tests verify identical fill dynamics within integration tolerances, actual per-unit charges, and replay reconciliation. Other market mismatches remain rejected.

| Responsibility | Evidence |
| --- | --- |
| Frozen control | Time-independent quotes at a nonzero frozen time; distinct solve/execution horizons; invalid times and unsupported policies rejected |
| Forward probabilities | Independent dense exponential on a three-state chain; high-rate mass and nonnegativity regression |
| Cost information | Actual versus estimated cost separation for three control types; matching still checks rates, sizes, drift, horizon and flow identities |
| Flow accounting | Original expected requested-volume denominators, null zero-probability service, aggregate/flow reconciliation |
| Policy controls | Zero-cost equality, zero-strength informed reduction, service reallocation and common charged costs |
| Commands | End-to-end exports, repeated deterministic bytes, convergence/sensitivity status, invalid inputs and altered source checksum rejected before output writes |

## Executed checks

```bash
.venv/bin/python -B -m pytest -q
.venv/bin/ruff check src tests
.venv/bin/ruff format --check src tests
uv build --offline --no-build-isolation --python /opt/codex/runtimes/codex-primary-runtime/dependencies/python/bin/python --out-dir /tmp/mtp-week8-dist
.venv/bin/python -B -m mtp.cli.reconstruct_raw_target
.venv/bin/python -B -m mtp.cli.compare_flow_costs
```

- 265 tests passed in 129.29 seconds, including 13 new cases relative to merged PR #8. Pytest treats warnings as errors.
- Ruff lint passed; all 61 Python files passed format checks.
- The source distribution and wheel built with the installed runtime build tools, without additional dependencies. Build isolation was disabled for the offline build because its setuptools dependency was not cached for an isolated build.
- The built wheel was unpacked into `/tmp/mtp-week8-wheel`. Package origin was asserted to be that directory. Both full studies were run from `/tmp/mtp-week8-outside`, using explicit absolute paths for configuration/study/source-data and `PYTHONPATH` pointing to the unpacked wheel. Seven reconstruction outputs and six flow-study outputs matched the saved bytes exactly. Only `timings.json` was excluded in each study. Configuration and paper files remain external research inputs rather than wheel resources.
- The generated summaries match current source fingerprint `d89e10c4553e101e84d4f79eae92973961af420d01ebe7c1aa9983a59eeb62c6`.
- All 68 generated files in the eight earlier result directories retain their existing bytes. No earlier result pack was regenerated; its source fingerprint still identifies its generating implementation.
- All four PDF hashes match the pinned paper manifest. All four extracted BC2026 image hashes match the extraction manifest. Documentation links and diff whitespace were checked.
- All 27 flow-policy forward summaries reconcile fills, volume, spread revenue, charged costs, and original requested volume. All 3456 replay rows reconcile filled volume and actual flow costs; requested volume bounds fills.
- All four new figures were inspected for labels, legends, units, source uncertainty, strength, and the separation of expected service and penalized objectives.

## Observed research results and limits

All 28 selected BC2026 observations agree within declared three-pixel graphical tolerances. Across strengths, final 0.5-to-1-day initial quote changes are at most 2.33e-5 basis point. Maximum frozen forward mass error is 2.94e-14. Strength-10 initial quotes change by at most 3.86e-13 on 3000-to-6000-step refinement, while the maximum aligned value-table change remains 0.152268 normalized cash. This does not prove uniform value accuracy, spatial convergence, or time accuracy at every strength.

Volatility and the original source discretization/normalization/stationarity details remain unconfirmed. Volatility sensitivity changes quotes materially. The reconstruction uses declared choices rather than identifying missing parameters from graphical fit. Quantitative checks cover selected Figures 1 to 3 and 5 observations; Figure 4 is qualitative and other approximation variants remain outside scope.

The flow study uses 128 paired independent paths per case. A 32-path pilot at gap 0.8/strength 20 gave paired objective standard error about 0.599, motivating a fixed 128-path budget. The final informed-minus-unaware objective interval is [-0.175525, 1.407460], with mean 0.615967. Every nonzero-cost information-effect interval contains zero; the saved data preserve these inconclusive cases and negative sample estimates. Strong raw targeting raises service while net PnL can become negative, including for the informed policy. These results establish an accounting/information baseline, not a statistically uniform information gain, quality-weighting benefit, or matched-service frontier.
