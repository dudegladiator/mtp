# Foundations verification

Prepared on 22 November 2026. Scope: model conventions, four-paper audit, minimal Python environment, and the zero-inventory-cost logistic quote problem. This capability is a foundation for the complete simulator, paper reproductions, and final demonstration.

## Deliverables and acceptance

| Acceptance item | Evidence | Status |
| --- | --- | --- |
| Source audit for all four papers | [Selected targets, source parameters, and unresolved inputs](../source-audit.md) | Audited. Exact numerical matching remains conditional on the recorded gaps. |
| Explicit signs and units | [Model contract](../model-contract.md), including dealer buy/sell cash examples | Complete |
| Static derivation and independent validation | [Mathematical notes](../static-quoting.md), direct-objective optimization and first-order tests | Complete |
| Locked environment and repeatable exports | `pyproject.toml`, `uv.lock`, [CSV, PNG, and JSON results](../../results/static-quotes/README.md) | Verified in the working environment and a fresh virtual environment |

## Code organization

`mtp.quotes` contains the model calculations. `mtp.cli.export_quotes` is the command-line entry point, with its integration tests in `tests/cli/test_export_quotes.py`. Mathematical notes and saved results use topic-based names. Research artifacts and reviews are named by capability. The project conventions in `AGENTS.md` preserve this separation for future work.

The entry-point rename first changed the existing integration tests to the new command. All three failed because the new module was absent, then passed after the move. The mathematical implementation was unchanged.

## Test-first development record

Each group was written and executed before its production implementation. The observed failure was an absent module or method for the requested behavior. Implementation followed that failure, then the same group was rerun successfully.

| Stage | Observed failing run | Passing run after implementation |
| --- | --- | --- |
| Fill probability | Test collection failed because `mtp.quotes` was absent | 15 tests passed |
| Expected spread revenue | 3 tests failed because `expected_revenue` was absent | 18 tests passed in total |
| Analytic quote optimum | 20 tests failed because `optimal_offset` was absent | 38 tests passed in total |
| Command-line exports | 3 tests failed because the export entry point was absent | 3 exporter tests passed, 41 tests in total |

The suite covers hand-calculated probabilities and revenue, the exact optimum for $\alpha=-2,\beta=1$, an independent numerical optimizer over 12 parameter combinations, first-order residuals, monotonicity, price-unit conversion, floating-point saturation, parameter validation, exported values, repeatable file bytes, and invalid CLI inputs.

The maximum relative offset difference from independent bounded optimization was $1.75\times10^{-8}$ against a $10^{-7}$ tolerance. The maximum first-order residual in the five checked cases was $1.08\times10^{-13}$ against a $10^{-10}$ tolerance.

## Verification performed

From the repository root:

```bash
uv sync --locked
uv run --locked pytest -q
uv run --locked ruff check src tests
uv run --locked ruff format --check src tests
uv run --locked python -m mtp.cli.export_quotes
uv build
```

Observed after review fixes: 43 tests passed, Ruff reported no violations, all six Python files were formatted, and both source distribution and wheel built successfully. The pricing plot was visually inspected for readable labels and the marked revenue maximum.

Fresh virtual-environment check:

```bash
UV_PROJECT_ENVIRONMENT=/tmp/mtp-static-quotes-clean-env uv sync --locked --link-mode=copy
UV_PROJECT_ENVIRONMENT=/tmp/mtp-static-quotes-clean-env uv run --locked pytest -q
UV_PROJECT_ENVIRONMENT=/tmp/mtp-static-quotes-clean-env uv run --locked python -m mtp.cli.export_quotes --output-dir /tmp/mtp-static-quotes-clean-results
```

Observed after review fixes: 43 tests passed again. The PNG, CSV, and JSON files were byte-identical to the committed default exports on this machine. All four paper PDF checksums matched `papers/manifest.json`.

| Environment component | Verified version |
| --- | --- |
| Python | 3.12.14 |
| uv | 0.13.9 |
| NumPy | 2.5.5 |
| SciPy | 1.18.1 |
| Matplotlib | 3.11.2 |
| pytest | 9.2.0 |
| Ruff | 0.17.6 |

The commit containing these exports is their code revision. Dependency artifacts and hashes are in `uv.lock`. This deterministic calculation has no seed, time grid, or inventory boundary. Those records become necessary when simulation and dynamic control are implemented.

## Findings and next capability

The static example shows that widening a quote increases revenue conditional on execution while decreasing execution probability. Their product has a unique optimum. At default parameters, a quote offset near 0.52374 produces about 4.53% execution probability. These are model outputs under declared generic units.

The source audit selected G2017's Model B markers in Figures 8 and 9 and the BEGV2021 two-asset quote comparisons. BC2026 still needs volatility, unit, discretization, and stationary-policy clarification. N2026's large-universe generator remains unavailable in the collected source. The project will preserve these distinctions when reporting future reconstructions and numerical matches.

The next capability is to implement the seeded opportunity tape and test the cash/inventory ledger against the examples in the contract. The current static optimum provides its first quoting policy.

## Deep review and corrections

The review started from PR head `9218fdd984284d366c149c116c68c39b173ff80b`. All 30 local repository files matched that remote tree before edits. The base branch contained planning and papers. This PR adds a local Python calculation and export command, with no network service or existing production consumer to migrate.

The mathematical derivation, source-to-implementation mapping, command execution, file writes, tests, dependency lock, package layout, and repository conventions were inspected. The core optimizer uses constant-time special-function evaluation. Vector calculations scale with the number of offsets. Plotting remains in the CLI layer.

| Severity | Finding and trigger | Resolution and verification |
| --- | --- | --- |
| Low | Finite inputs can yield an infinite bid, ask, or plot endpoint. Previously, a JSON serialization failure could occur after PNG and CSV writes, leaving an old summary alongside new curves. | Confirmed by two failing regressions. `src/mtp/cli/export_quotes.py:32` now validates derived prices and the plot range before computation or output writes. Both cases return an argument error and preserve existing files. |
| Minor | `.github/PULL_REQUEST_TEMPLATE.md:3` still required a weekly framing, conflicting with the capability roadmap. | Updated the question and checklist to describe the implemented capability. Verified by reading the template against `AGENTS.md` and the roadmap. |

| Test layer | File | What it exercises |
| --- | --- | --- |
| Numerical unit tests | `tests/test_quotes.py` | Hand calculations, monotonic fills, stable saturation, independent objective optimization, first-order residuals, units, and input validation |
| CLI integration | `tests/cli/test_export_quotes.py` | Real subprocess entry point, exported values, repeatable files, invalid inputs, and preservation of existing exports when derived values overflow |

The independent numerical objective does not call the analytic optimizer. Existing normal-parameter and repeated-export tests act as controls for the validation fix. The two new tests were observed failing before the fix and passing afterward.

| Repository convention | Result | Evidence |
| --- | --- | --- |
| Modules describe responsibility | Pass | `mtp.quotes`, `mtp.cli.export_quotes` |
| Work supports the full MTP system | Pass | Capability roadmap and source audit preserve simulation and reproduction goals |
| Research artifacts use descriptive names | Pass | Static-quoting notes and `results/static-quotes/` |
| CLI calls shared model calculations | Pass | Export command imports `LogisticQuoteModel` |
| Tests follow responsibility | Pass | Model unit tests and CLI integration tests |
| Changes stay small and concrete | Pass | One model, one command, and validation at the argument boundary |
| Verified commits use the personal account | Pass | Reviewed commit author and committer are `dudegladiator`. The user explicitly authorized review fixes and merging. |

Security inspection found no runtime network calls, credentials, shell execution, shared tenant state, or permission bypass. User-selected output paths are used only for the three documented export files. No further confirmed correctness or architecture defect remained after the fixes.

GitHub reported zero check runs and zero commit-status contexts at the reviewed head. Verification therefore uses the documented local and fresh-environment checks. Published numerical-figure reproduction and unresolved source inputs remain separate research tasks.
