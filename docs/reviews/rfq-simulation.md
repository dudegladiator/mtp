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

The initial implementation had 96 passing cases, including the 43 existing tests. Full review added nine regression and control cases, bringing the suite to 105.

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

Observed after review fixes: 105 tests passed, Ruff passed, all 16 Python files were formatted, and the source distribution and wheel built. The plot was visually checked for readable prices, inventory limits, cash, and PnL. The default path's maximum absolute PnL reconciliation error is below $3\times10^{-12}$.

Fresh environment and repeatability:

```bash
UV_PROJECT_ENVIRONMENT=/tmp/mtp-rfq-review-env uv sync --locked --link-mode=copy
UV_PROJECT_ENVIRONMENT=/tmp/mtp-rfq-review-env uv run --locked pytest -q
UV_PROJECT_ENVIRONMENT=/tmp/mtp-rfq-review-env uv run --locked python -m mtp.cli.simulate --output-dir /tmp/mtp-rfq-review-results
```

Observed after review fixes: all 105 tests passed again and all six generated files matched the saved default run byte for byte on this machine. Package versions remain pinned by the existing `uv.lock`. The run summary records those versions and a fingerprint of all package Python source files.

The built wheel was additionally installed into the clean environment without the editable project. Its command ran from outside the checkout using an explicit configuration path. The module loaded from `site-packages`, every new module was present in the wheel, and all six generated files again matched the saved run exactly.

## Review boundaries

The policies are a constant spread and the existing zero-inventory-cost, zero-flow-cost static quote rule. Inventory limits are enforced by the engine. The flow-cost scenario therefore evaluates these as baselines, with no claim that either solves the dynamic cost-and-risk problem.

The terminal inventory charge affects net PnL while trading cash and inventory remain visible. Opportunity tapes are exogenous, with explicit synthetic flow costs and no duplicate price-jump charge. Results distinguish event and size-weighted service. Unknown ratios are represented by `null`.

The saved path is illustrative. HJB control, forward-law verification, paper-figure reproduction, Monte Carlo comparisons with uncertainty, and Streamlit integration remain separate capabilities. No dependency or framework was added for this change.

G2017's exponential executed-trade intensity also needs an explicit mapping to an opportunity process before using this logistic RFQ engine for its simulation benchmark. That source-model distinction remains in the reproduction scope.

## Full PR review and corrections

Review began at `19030b94de464a2f780e709d93a6174254bc71f4`. All 50 local repository files matched the remote PR tree before edits. Production modules, tests, configuration, exported results, scientific conventions, and package metadata were inspected. The base branch supplied static quoting. This PR adds RFQ replay and local exports without changing the existing quote command.

| Severity | Confirmed finding | Correction and regression coverage |
| --- | --- | --- |
| Medium | At the reviewed head, `src/mtp/simulation.py:113` and `src/mtp/accounting.py:49` used binary addition for positions. This could reject $0.1+0.2$ at limit 0.3, block the last of 100 decimal fills, or lose a one-unit change at a large position. | `accounting.py` now provides one decimal-quantity projection used by `simulation.py` and trade posting. Tests cover both boundaries, real overshoot controls, repeated fills, and large integer positions. |
| Medium | At the reviewed head, `src/mtp/events.py:49` and `src/mtp/events.py:107` retained caller-owned lists in frozen records. Later list edits could alter configured rates/costs or remove events from a validated tape. | `events.py` copies market collections and opportunities into tuples. Regression tests mutate the original lists and verify that the saved configuration and tape remain unchanged. |

The nine added cases initially produced seven failures. The two real-overshoot controls already passed. After the corrections all nine pass, alongside the original suite. The fix preserves the strict inventory bound and shares the same quantity calculation between admissibility and posting.

| Test layer | Files | Actual coverage |
| --- | --- | --- |
| Accounting | `test_accounting.py` | Hand-calculated cash/wealth, one-time costs, and preserved integer quantities |
| Sampling and snapshots | `test_events.py` | Poisson/Brownian scaling, independent random streams, range checks, and detached collections |
| Policy interface | `test_policies.py` | Baseline quotes and current-information context |
| Replay and metrics | `test_simulation.py` | Fill thresholds, limits, decimal positions, terminal intervals, attribution, and service denominators |
| CLI integration | `cli/test_simulate.py` | Independent ledger reconstruction from CSV, metadata, repeatability, and input-error preservation |
| Existing behavior | `test_quotes.py`, `cli/test_export_quotes.py` | Original model calculations and static export command |

| Repository convention | Result | Evidence |
| --- | --- | --- |
| Responsibility-based modules | Pass | Generation, accounting, policies, replay, and CLI remain separate |
| Full MTP goal | Pass | Simulator supports later control and reproduction, with source-model gaps explicit |
| Topic-based artifacts | Pass | Scenario and verification files use descriptive names |
| Shared model calculations | Pass | Both commands call the existing package calculations |
| Tests by responsibility | Pass | Unit, replay, and real-subprocess tests cover their respective boundaries |
| Small, concrete changes | Pass | Corrections are centralized at quantity updates and snapshot construction |
| Verified personal-account commits | Pass | Personal-account commit identity and the final merge revision are checked. The user authorized fixes and merging. |

Generation sorts request times, and replay scales linearly with opportunities for a fixed numerical configuration. There is no runtime network access, credential use, shell execution, shared tenant state, or persistent process-global cache. The CLI stages calculations and rendering before writing its six declared output files. No further confirmed correctness, architecture, or security issue remained after review. GitHub had no configured check runs at the reviewed head, so verification is documented locally and in a clean environment.
