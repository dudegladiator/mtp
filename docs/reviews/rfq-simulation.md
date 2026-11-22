# RFQ simulation verification

This change implements the event engine and accounting capability in the [implementation roadmap](../implementation-roadmap.md). The package separates generation, policies, accounting, replay, and export responsibilities. The supplied scenario uses one bond, two labelled flow types, and three sizes with explicitly declared synthetic units.

## Test-first development record

| Component | Observed failing check before implementation | Passing component check |
| --- | --- | --- |
| Accounting | Collection failed because `mtp.accounting` was absent | 14 cases |
| Opportunity and price generation | Collection failed because `mtp.events` was absent | 16 initial cases |
| Quote policies | Collection failed because `mtp.policies` was absent | 4 cases |
| Policy replay | Collection failed because `mtp.simulation` was absent | 13 cases |
| Command and exports | 5 CLI tests failed because `mtp.cli.simulate` was absent | 5 cases |
| Price-range regression | A finite but unrepresentable drift/horizon combination raised a NumPy overflow | Added a finite-path check, then all 17 generation cases passed |

Together with the 43 existing tests, the suite contains 96 passing cases.

## Meaningful checks

- The dealer-side buy/sell examples match the model contract, and round-trip spreads and per-unit costs reconcile.
- A hand-worked round trip separates two currency units of spread from ten units of price PnL. Inventory exposure is 25 asset-unit squared days.
- Terminal marking, initial nonzero inventory, flow costs, and a terminal inventory charge are tested independently.
- Blocked and unfilled requests preserve the service denominator. Zero opportunity volume produces undefined ratios.
- Hard limits hold, stored execution uniforms use a strict probability threshold, and two policies reuse the same opportunity objects.
- Policy callbacks receive current requests and balances without execution draws or future prices.
- Deterministic replay preserves the tape. Separate price randomness leaves request marks and execution draws unchanged when volatility changes.
- Across a fixed set of 1000 seeds, opportunity counts match the declared Poisson rate and horizon, and terminal price variance matches Brownian time scaling. These tests detect rate and time-unit mistakes.
- CLI tests rebuild cash and inventory independently from exported transactions, match both ledgers to the common tape, check metadata, and verify repeated export bytes.
- Invalid configurations, including unknown top-level parameters, leave existing output files intact.

## Commands and observed results

```bash
uv run --locked pytest -q
uv run --locked ruff check src tests
uv run --locked ruff format --check src tests
uv run --locked python -m mtp.cli.simulate
uv build
```

Observed: 96 tests passed, Ruff passed, all 16 Python files were formatted, and the source distribution and wheel built. The plot was visually checked for readable prices, inventory limits, cash, and PnL. The default path's maximum absolute PnL reconciliation error is below $3\times10^{-12}$.

Fresh environment and repeatability:

```bash
UV_PROJECT_ENVIRONMENT=/tmp/mtp-rfq-clean-env uv sync --locked --link-mode=copy
UV_PROJECT_ENVIRONMENT=/tmp/mtp-rfq-clean-env uv run --locked pytest -q
UV_PROJECT_ENVIRONMENT=/tmp/mtp-rfq-clean-env uv run --locked python -m mtp.cli.simulate --output-dir /tmp/mtp-rfq-clean-results
```

Observed: all 96 tests passed again and all six generated files matched the saved default run byte for byte on this machine. Package versions remain pinned by the existing `uv.lock`. The run summary records those versions and a fingerprint of all package Python source files.

The built wheel was additionally installed into the clean environment without the editable project. Its command ran from outside the checkout using an explicit configuration path. The module loaded from `site-packages`, every new module was present in the wheel, and all six generated files again matched the saved run exactly.

## Review boundaries

The policies are a constant spread and the existing zero-inventory-cost, zero-flow-cost static quote rule. Inventory limits are enforced by the engine. The flow-cost scenario therefore evaluates these as baselines, with no claim that either solves the dynamic cost-and-risk problem.

The terminal inventory charge affects net PnL while trading cash and inventory remain visible. Opportunity tapes are exogenous, with explicit synthetic flow costs and no duplicate price-jump charge. Results distinguish event and size-weighted service. Unknown ratios are represented by `null`.

The saved path is illustrative. HJB control, forward-law verification, paper-figure reproduction, Monte Carlo comparisons with uncertainty, and Streamlit integration remain separate capabilities. No dependency or framework was added for this change.

G2017's exponential executed-trade intensity also needs an explicit mapping to an opportunity process before using this logistic RFQ engine for its simulation benchmark. That source-model distinction remains in the reproduction scope.
