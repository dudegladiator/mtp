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
uv build --offline --no-build-isolation --python /opt/codex/runtimes/codex-primary-runtime/dependencies/python/bin/python --out-dir /tmp/mtp-review9-final-dist
.venv/bin/python -B -m mtp.cli.reconstruct_raw_target
.venv/bin/python -B -m mtp.cli.compare_flow_costs
```

- 266 tests passed, including 14 new cases relative to merged PR #8. Pytest treats warnings as errors.
- Ruff lint passed; all 61 Python files passed format checks.
- The source distribution and wheel built with the installed runtime build tools, without additional dependencies. Build isolation was disabled for the offline build because its setuptools dependency was not cached for an isolated build.
- The built wheel was unpacked into `/tmp/mtp-review9-final-wheel`. Package origin was asserted to be that directory. Both full studies were run from `/tmp/mtp-review9-final-outside`, using explicit absolute paths for configuration/study/source-data and `PYTHONPATH` pointing to the unpacked wheel. Seven reconstruction outputs and six flow-study outputs matched the saved bytes exactly. Only `timings.json` was excluded in each study. Configuration and paper files remain external research inputs rather than wheel resources.
- The generated summaries match current source fingerprint `db7615747170c90cc2ac96e4509d5ad1a0af07b4930953b7ef898933565d1155`.
- All 68 generated files in the eight earlier result directories retain their existing bytes. No earlier result pack was regenerated; its source fingerprint still identifies its generating implementation.
- All four PDF hashes match the pinned paper manifest. All four extracted BC2026 image hashes match the extraction manifest. Documentation links and diff whitespace were checked.
- All 27 flow-policy forward summaries reconcile fills, volume, spread revenue, charged costs, and original requested volume. All 3456 replay rows reconcile filled volume and actual flow costs; requested volume bounds fills.
- All four new figures were inspected for labels, legends, units, source uncertainty, strength, and the separation of expected service and penalized objectives.

## Observed research results and limits

All 28 selected BC2026 observations agree within declared three-pixel graphical tolerances. Across strengths, final 0.5-to-1-day initial quote changes are at most 2.33e-5 basis point. Maximum frozen forward mass error is 2.94e-14. Strength-10 initial quotes change by at most 3.86e-13 on 3000-to-6000-step refinement, while the maximum aligned value-table change remains 0.152268 normalized cash. This does not prove uniform value accuracy, spatial convergence, or time accuracy at every strength.

Volatility and the original source discretization/normalization/stationarity details remain unconfirmed. Volatility sensitivity changes quotes materially. The reconstruction uses declared choices rather than identifying missing parameters from graphical fit. Quantitative checks cover selected Figures 1 to 3 and 5 observations; Figure 4 is qualitative and other approximation variants remain outside scope.

The flow study uses 128 paired independent paths per case. A 32-path pilot at gap 0.8/strength 20 gave paired objective standard error about 0.599, motivating a fixed 128-path budget. The final informed-minus-unaware objective interval is [-0.175525, 1.407460], with mean 0.615967. Every nonzero-cost information-effect interval contains zero; the saved data preserve these inconclusive cases and negative sample estimates. Strong raw targeting raises service while net PnL can become negative, including for the informed policy. These results establish an accounting/information baseline, not a statistically uniform information gain, quality-weighting benefit, or matched-service frontier.

## Final pull request review

Reviewed all production changes against the base, then traced the CLI inputs through control construction, frozen execution, forward rewards, replay accounting, confidence intervals, source comparisons, and exported labels. GitHub reported no CI check runs, commit statuses, submitted reviews, or review threads at the reviewed head. Local checks therefore supply execution evidence.

| Finding | Trigger and outcome | Resolution and coverage |
| --- | --- | --- |
| Medium, corrected: quote-size selection depended on list order | With sizes ordered 2 then 1, the CLI exported size-2 quotes under a size-1 title and omitted an otherwise admissible size-1 ask at inventory -1 | Select the minimum request size, expose `quote_size`, and derive the plot label from it. The reconstruction CLI regression first failed on the blank ask, then passed after the fix. |
| Medium, corrected: floating-point boundary checks hid valid decimal-grid quotes | With inventory -0.2, size 0.1 and cap 0.3, direct subtraction rounded past the boundary and omitted a valid ask (and the symmetric bid) | Use the shared decimal inventory projection for both export boundary checks. The decimal-grid regression failed before the fix; integer and decimal cases verify both sides after correction. |

No further correctness, architecture, performance, test-quality, or security defects were confirmed within the reviewed scope. Constant-generator reward scaling preserves the probability/reward dependency structure; cost estimates affect controls while actual costs affect accounting. Original service denominators include blocked opportunities. Shared random tapes and path-level pairing remain consistent. Earlier no-target controls retain their existing behavior.

| Repository convention | Assessment and evidence |
| --- | --- |
| Domain names and integrated research scope | Satisfied: reconstruction and flow-cost modules/results use capability names and shared model code |
| Model code under `src/mtp`, CLIs under `src/mtp/cli` | Satisfied: orchestration/rendering stays in the CLI and common control/evaluation stays in model modules |
| Tests by responsibility | Satisfied: stationary execution, cost information, flow comparison, and CLI exports have distinct coverage |
| Dependencies only when needed | Satisfied: no dependency or lock changes |
| Surgical changes and existing style | Satisfied: the review fixes change quote selection/reporting, export boundary checks, and their regressions; Ruff enforces imports and format |
| Verified personal-account PR workflow | Local tests, package builds, isolated-wheel output comparisons, checksum checks, and expected-head publication are recorded for the reviewed change |

Security review found no new credentials, network operations, global user/tenant state, dynamic code execution, or permission changes in the model/CLI paths. Inputs are local research configuration and pinned paper data. Export paths remain explicit user choices. Source and marker checksums are verified before calculations; validation and rendering finish before writes begin. Export writes are not transactional across files, so an operating-system write failure can leave a partial pack; no atomic-publication guarantee is claimed.

Regenerating both default studies leaves all economic values, source-comparison errors, samples, CSV curves, and figures unchanged. Only quote-size/source metadata and single-run timings change.

Remaining research limitations are the declared missing source inputs, selected graphical coverage, lattice/strength limits on convergence evidence, marginal finite-budget intervals, and fixed preferred targets rather than matched attained service. These remain visible in the result packs and do not justify an exact source-replication or quality-benefit claim.
