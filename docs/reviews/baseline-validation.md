# Baseline-validation verification

Verified on 22 November 2026 in the locked Python 3.12.14 environment. This work follows the reviewed inventory-control implementation merged in [PR #4](https://github.com/dudegladiator/mtp/pull/4).

## Evidence

```bash
uv run --locked pytest -q
uv run --locked ruff check src tests
uv run --locked ruff format --check src tests
uv build --out-dir /tmp/mtp-validation-dist
uv run --locked python -m mtp.cli.validate_baseline
uv run --locked python -m mtp.cli.solve_inventory
uv run --locked python -m mtp.cli.simulate
```

All **172 tests pass** after the full PR review, Ruff checks pass, all 31 Python files are formatted, and source/wheel builds pass. The validation command also ran from `/tmp` against the unpacked built wheel, with explicit paths to all research inputs and the same locked runtime dependencies. All nine outputs matched the repository command byte for byte. This checks packaged imports and execution, not a clean-machine dependency installation.

The existing simulator and control exports were regenerated for the new package fingerprint. Their numerical results are retained. All four PDF hashes still match the manifest. The source pages and both new result plots were inspected visually.

## Test-first record

Forward/statistics tests first failed at missing modules; exponential-control and validation-CLI tests likewise failed before implementation. The tests then verified the behavior below. During review, integration-refinement diagnostics were changed from a maximum across differently dimensioned quantities to separate per-metric changes. The updated export test failed at the absent field before the correction.

| Layer | Verification |
| --- | --- |
| Forward probabilities | Two-state closed-form probabilities agree within $10^{-9}$; unreachable states remain zero and probability mass is conserved. |
| Forward rewards | Analytic fill counts/volumes, blocked opportunities, execution cost, drift PnL, inventory exposure, terminal charge, and risk objective agree. |
| HJB connection | Independent policy evaluation approaches the HJB correction under 80/160-step refinement, with the finer error below 0.002. |
| Replay connection | A 256-seed study agrees with independently calculated expectations within five-standard-error regression tolerances for PnL, objective, fills, and terminal inventory. |
| Supported policies | Price/cash-dependent callables, mismatched inventory-policy configurations, and off-grid initial inventory are rejected. |
| Confidence intervals | A five-number hand example verifies sample variance, standard error, Student quantile, confidence, and sample count; undefined/nonfinite samples are rejected. |
| Exponential maximizer | Independent bounded quote optimization verifies offsets and Hamiltonians for signed slopes. |
| Exponential control | No-arrival solution, terminal condition, value symmetry, quote symmetry, hard boundaries, and invalid parameters are checked. |
| Published graphical reference | All 16 source circles agree within their declared extraction tolerance under the declared zero terminal-cost assumption. |
| CLI integration | Configured inputs, seed lists, probability diagnostics, marginal intervals, per-metric refinement, source comparison, and all nine output files are checked; repeated outputs match bytes and invalid path counts preserve existing files. |

## Observed research results

- In the 512-path default, forward expectations for PnL, objective, exposure, and filled volume lie within the corresponding simulation mean intervals for all three policies. These marginal intervals do not establish simultaneous coverage.
- The inventory policy's forward objective is 28.8285143403 versus its 600-step HJB correction of 28.8326298645. This gap is much larger than forward integration refinement and consistent with the recorded HJB time discretization error.
- The paired inventory-control-minus-static objective improvement is 4.423026, with 95% mean interval [2.935655, 5.910397]. The paired raw-PnL difference is -1.336868, with interval [-2.738871, 0.065135]. Interpret this as a risk/objective trade-off within the declared synthetic model.
- Maximum G2017 initial-quote marker error is $1.68\times10^{-10}$ dollars per dollar face. Tightened integration changes quotes by at most $5.6\times10^{-13}$. Raising the declared terminal cost from zero to $1/k$ changes initial quotes by at most $9.1\times10^{-9}$.

## Review and limitations

The forward generator is assembled independently of the simulator and HJB update, with explicit admissibility and rate/size/flow factors. Its supported built-in policies are independent of Brownian prices, which is required for the inventory-only reduction. Arbitrary policies need a larger state model. Probability errors are reported rather than silently renormalized. Refinement diagnostics retain each metric's units.

The exponential benchmark uses a separate execution-intensity model in source units. It is not treated as a bounded RFQ probability. Graphical coordinates, calibration, uncertainty, and PDF hash are retained with the reference data. The chosen terminal cost is an explicit assumption, and close agreement does not recover the author's undocumented convention.

No new dependencies, credentials, network calls, external services, or permissions were added to runtime execution. Research inputs are read as configuration/data, with output validation/rendering before file writes. There is no new application or weekly demo structure. The next capability is the single-bond quadratic approximation and its error/runtime study.

## Full PR review before merge

Reviewed every production addition against PR #5's base, the published-source mapping, documented contracts, actual test assertions, generated artifacts, and package conventions. The workflow adds offline research validation and a source-unit benchmark. Existing replay behavior is retained; earlier saved summaries carry the current package fingerprint. GitHub has no configured check runs for this head, so the verification evidence is local.

| ID | Severity | Confirmed trigger, outcome, and correction | Regression evidence |
| --- | --- | --- | --- |
| R1 | Medium | `exponential_control.py:70`: integer-valued notionals above the int64 squaring range overflowed before solution arrays were converted to float. A no-arrival cap of four billion produced +122.337 instead of the analytic -800 risk correction. Construct the grid as float before arithmetic. | Integer/float inputs now produce the same table and the endpoint matches -800. |
| R2 | Medium | `forward.py:95`: accepting subclasses with `isinstance` allowed an overridden price-dependent policy, while the forward generator silently evaluated the parent's built-in formula. Require concrete supported policy types. | An overriding spread subclass is rejected before integration. |
| R3 | Medium | `cli/validate_baseline.py:204`: a negative reference index could wrap to another inventory, an excessive positive index raised a traceback, and an unknown side was treated as an ask. Validate side, index, and quote admissibility before comparison. | Both out-of-domain directions and an invalid side return a clear CLI error without overwriting existing outputs. |
| R4 | Low | `cli/validate_baseline.py:100`: a custom nonzero terminal-cost configuration still produced a plot claiming zero terminal cost. Pass the actual configured cost to the title. | A plot configured with 0.01 displays 0.01. |

All four findings were observed as failing regressions before their fixes and re-read against the corrected code. No further blocking findings were confirmed.

| Review area | Evidence and outcome |
| --- | --- |
| Mathematics and correctness | Forward transition/reward factors, boundary treatment, drift expectation, risk/terminal charges, Student intervals, pairing, exponential Hamiltonian, and source-unit mapping were traced end to end. Existing analytic, ODE, sampling, and marker checks remain controls. |
| Architecture and performance | Numerical calculations remain in domain modules; the CLI composes runs and exports. No new dependencies, process-global mutable state, network work, cache invalidation, or material performance regression is introduced by the fixes. |
| Test quality | `test_forward.py` checks probability/reward identities, supported policies, HJB convergence, and seeded replay; `test_statistics.py` checks a hand-worked interval; `test_exponential_control.py` checks optimization, terminal conditions, numeric types, and source markers; CLI tests check provenance, outputs, repeatability, and preservation on rejection. |
| Repository conventions | Domain-based names, core/CLI separation, responsibility-based tests, source attribution, explicit assumptions, pinned inputs, saved results, and progress documentation are present. Ruff enforces imports, error checks, formatting, and line length. |
| Security and permissions | Runtime reads declared local inputs and writes the selected output directory. No credentials, external service calls, permission bypasses, or shared user state were added. Input values are not executed. Filesystem failures during export writes remain nontransactional, as before. |

The default synthetic statistics and G2017 marker errors are unchanged by these corrections. The source plot now states the effective terminal cost, and regenerated summaries retain the updated source fingerprint. The missing author-specific terminal convention remains a documented research limitation.
