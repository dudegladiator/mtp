# Inventory-control verification

Verified on 22 November 2026 with Python 3.12.14 and the locked environment. The implementation follows the Model B reduction and logistic quote formulas cited in [the derivation](../inventory-control.md). The experiment is independently specified and synthetic.

## Test-first implementation and review

The quote-slope tests first failed because the optimizer accepted no slope and had no Hamiltonian. The solver tests then failed at the missing module. Policy/objective, reporting, and CLI tests likewise failed at their missing capabilities before implementation. Two review regressions were observed before fixing them: a mismatched policy fill model was accepted, and unrepresentable value arithmetic emitted a warning before rejection.

| Check | Observed evidence |
| --- | --- |
| Logistic maximizer | Five signed slopes agree with independent bounded quote optimization to absolute quote tolerance $10^{-7}$ and relative Hamiltonian tolerance $10^{-10}$; vector and legacy static cases agree. |
| No arrivals | All table entries match the analytic drift/risk/terminal-cost solution within $10^{-14}$ absolute tolerance. |
| Independent ODE | A five-state scalar assembly evaluated with `solve_ivp` agrees with the 160-step reference within 0.002 absolute tolerance. |
| Rates, sizes, costs, and boundaries | A hand-assembled single step checks multiple request sizes, both sides, flow probabilities, execution costs, and omitted inadmissible jumps. |
| Symmetry and skew | Symmetric values agree within $10^{-14}$; bid/ask curves mirror across zero inventory, and long inventory makes bids wider and asks tighter. |
| Terminal behavior | Linear terminal cost and flow cost enter the slope once; zero terminal/flow costs recover static quotes at expiry. |
| Capacity value | With zero risk aversion, finite limits still affect pre-expiry quotes. Direct requests beyond the cap are rejected. |
| Numerical guards | Invalid costs, noninteger step counts, misaligned caps/sizes, off-grid positions, invalid times, unstable explicit steps, and unrepresentable values are rejected. |
| Solution ownership | Input array aliases cannot alter the stored solution, and write flags cannot be re-enabled. |
| Replay objective | A hand-worked exposure case subtracts inventory risk once while terminal cost remains in PnL; invalid risk aversion is rejected. |
| Policy integration | Current-state quotes match the reference; horizon/fill-model mismatches are rejected and replay accounting reconciles. |
| Reporting | All three policies appear in the comparison plot. Existing scenario validation and two-policy CLI checks still pass after shared helpers were extracted. |
| End-to-end exports | A small configured solve verifies archive shape, terminal values, quote boundaries, refinement, provenance, accounting, and all 11 repeated output files byte for byte. Invalid control inputs preserve existing exports. |

## Commands and results

```bash
uv run --locked pytest -q
uv run --locked ruff check src tests
uv run --locked ruff format --check src tests
uv build --out-dir /tmp/mtp-control-dist
uv run --locked python -m mtp.cli.solve_inventory
uv run --locked python -m mtp.cli.simulate
```

Results: **145 tests passed** after the full PR review, Ruff checks passed, all 23 Python files were formatted, and both wheel and source distribution built. The wheel was unpacked into a separate directory and the full control command run from `/tmp`, with explicit scenario/control paths and the locked runtime dependencies. Its 11 generated files matched the repository command byte for byte. This verifies packaged imports and execution; it is not a clean-machine dependency installation.

All four paper PDF hashes match `papers/manifest.json`. The original two-policy scenario retains its numerical results; its summary gains zero-risk objective fields and the current package fingerprint. Both control figures were visually inspected.

## Numerical findings

The saved default uses 81 inventory states, 600 time steps, and `dt * total_rate = 0.25`. Refining to 1200 and 2400 steps reduces the maximum aligned value change from 0.0127036664 to 0.0063456731. Maximum initial quote changes are 0.0002727894 and 0.0001367653. The initial correction changes from 28.8326298645 to 28.8305711671 and 28.8295432190. These differences support first-order time convergence; they are not rigorous error bounds.

Capacity sensitivity was checked separately, with all other parameters fixed at the default 600-step setup. Raising the cap from 40 to 60 changes the initial correction from 28.8326298645 to 29.1207302719 and the size-1 initial bid offset from 0.5572272038 to 0.5476125561. The maximum initial value change on the common inventory range is 1.3400048856. This changes the allowed trading actions, so it is a model sensitivity result. Reproduce it with:

```bash
uv run --locked python - <<'PY'
from dataclasses import replace
from pathlib import Path
from mtp.inventory_control import ControlConfig, solve_inventory
from mtp.scenario import load_scenario

_, market, dealer = load_scenario(Path("configs/inventory-control-scenario.json"), None)
config = ControlConfig(dealer.inventory_limit, terminal_cost_per_unit=dealer.terminal_cost_per_unit)
small = solve_inventory(market, config)
large = solve_inventory(market, replace(config, inventory_limit=60))
for solution in (small, large):
    print(solution.config.inventory_limit, solution.value_at(0, 0),
          solution.quote(0, 0, "bid", 1, "flow_a"))
print(max(abs(small.values[0] - large.values[0, 20:-20])))
PY
```

On the saved common tape, inventory control reduces integrated squared inventory by 24.8% against static quotes. Its penalized payoff is 7.5841343352, versus 7.8867212367 for static quotes. The largest absolute PnL reconciliation error is $1.47\times10^{-12}$. This single path illustrates behavior and makes no expected-performance claim.

## Remaining validation

- Propagate a fixed policy's inventory law and compare expected gain, service, risk, and terminal effects with Monte Carlo confidence intervals.
- Implement the exponential execution intensity needed for G2017's selected figures and resolve the source-specific terminal-cost choice.
- Keep solver accuracy, capacity sensitivity, statistical uncertainty, and source-reproduction discrepancies distinct.
- Add approximation and service-target methods before integrating the final Streamlit demonstration.

## Full PR review before merge

Reviewed all production changes against PR #4's base, the derivation, test assertions, package conventions, and exported results. The two existing CLI workflows retain their configuration and accounting contracts. There are no network calls, credentials, shared mutable caches, or new permissions in the implementation. Export validation runs before files are written; filesystem failures during the write phase are not transactional.

| Finding | Severity | Evidence and resolution |
| --- | --- | --- |
| Large negative slopes lose quote precision | Medium | With alpha 0, beta 1, and slope -1e20, the old sum returned offset 0 and achieved only half the Hamiltonian. Added failing regression tests and evaluated the equivalent identity delta = (-alpha - log(omega))/beta when omega > 1. All three large-slope cases now agree with the Hamiltonian. |

| Layer | Files | What the tests actually exercise |
| --- | --- | --- |
| Mathematics | `test_quotes.py`, `test_inventory_control.py` | Independent scalar objectives, analytic solution, independent ODE assembly, rate/size/cost factors, boundaries, refinement, lattice alignment, and ownership |
| Replay | `test_accounting.py`, `test_events.py`, `test_policies.py`, `test_simulation.py` | Dealer sides, seeded randomness, no future information, matching quote models, cash/PnL attribution, and risk objective |
| Exports | `test_reporting.py`, `cli/test_simulate.py`, `cli/test_solve_inventory.py` | Three plotted policies, complete output contents, provenance, repeatability, and invalid inputs preserving files |

| Repository convention | Result | Evidence |
| --- | --- | --- |
| Domain-based modules and tests | Pass | Control, quotes, replay, reporting, and scenario loading have responsibility-based names |
| Model code separate from entry points | Pass | HJB and quote formulas are in `src/mtp/`; CLIs orchestrate exports |
| Small changes and existing style | Pass | Review fix changes the quote expression and adds one parametrized regression |
| Sources, reproducibility, and progress | Pass | Derivation, configurations, hashes, refinement, saved outputs, and next validation are documented |
| Verification before merge | Pass | Fresh 145-test suite and Ruff checks pass after the correction |

No further blocking correctness, architecture, test-quality, convention, or security findings were confirmed. Remaining expected-value and published-figure validation is tracked as the next research capability, not claimed by this PR.
