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

Observed: 41 tests passed, Ruff reported no violations, all six Python files were formatted, and both source distribution and wheel built successfully. The pricing plot was visually inspected for readable labels and the marked revenue maximum.

Fresh virtual-environment check:

```bash
UV_PROJECT_ENVIRONMENT=/tmp/mtp-static-quotes-clean-env uv sync --locked --link-mode=copy
UV_PROJECT_ENVIRONMENT=/tmp/mtp-static-quotes-clean-env uv run --locked pytest -q
UV_PROJECT_ENVIRONMENT=/tmp/mtp-static-quotes-clean-env uv run --locked python -m mtp.cli.export_quotes --output-dir /tmp/mtp-static-quotes-clean-results
```

Observed: 41 tests passed again. The PNG, CSV, and JSON files were byte-identical to the committed default exports on this machine. All four paper PDF checksums matched `papers/manifest.json`.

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
