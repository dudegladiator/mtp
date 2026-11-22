# Quadratic-approximation verification

Verified on 22 November 2026 using the locked Python 3.12.14 environment. This capability implements the agreed single-bond BEGV approximation and its accuracy/runtime study after [PR #5](https://github.com/dudegladiator/mtp/pull/5).

## Commands and outcomes

```bash
uv run --locked pytest -q
uv run --locked ruff check src tests
uv run --locked ruff format --check src tests
uv build --out-dir /tmp/mtp-quadratic-reviewed-dist
uv run --locked python -m mtp.cli.compare_approximation
uv run --locked python -m mtp.cli.validate_baseline
uv run --locked python -m mtp.cli.solve_inventory
uv run --locked python -m mtp.cli.simulate
```

All **194 tests pass**, Ruff checks pass, all 37 Python files are formatted, and wheel/source builds pass. The built wheel was unpacked and the full four-case command run from `/tmp` with explicit input paths and the locked runtime dependencies. All nine deterministic outputs matched the repository run byte for byte. `timings.json` is intentionally measured separately. This checks package imports/execution, not a clean-machine dependency installation.

The existing simulation, inventory-control, and baseline-validation exports were regenerated with the new package fingerprint. No packages were added. All four PDF hashes continue to match the pinned manifest. The three new research plots were visually inspected.

## Test-first record

The derivative tests first failed at missing Hamiltonian derivatives. The quadratic solver and comparison tests failed at their missing modules. Policy tests failed at the absent policy; after adding it, the forward test exposed unsupported-policy rejection before its explicit integration. The CLI tests first failed because its command did not exist. Review tests exposed mismatched occupation-grid diagnostics and an empty plot when the first configured request size was inadmissible, before those corrections.

| Layer | Evidence |
| --- | --- |
| Hamiltonian derivatives | First and second derivatives agree with independent centered differences; the alpha -2, beta 1 case gives exactly -1/2 and 1/8; vector inputs match scalar evaluation. |
| Coefficient equations | Every no-arrival table point matches analytic drift/risk values; zero risk/drift gives static quotes and constant-inventory values; curvature matches the scalar Riccati closed form to $10^{-10}$ absolute tolerance. |
| Independent equation assembly | A two-size, two-flow, nonzero-cost/drift test assembles both quadratic Hamiltonians directly at selected inventories. Its finite-time derivative agrees with the coefficient solver within declared tolerances. |
| Shape and signs | Symmetric values/quotes mirror across zero; positive drift tightens bids and widens asks; curvature is nonnegative. |
| Contract | Terminal coefficients are zero; nonzero absolute terminal cost is rejected; time, lattice, request-size, and boundary rules are checked; arrays have no mutable aliases. |
| Replay | The quadratic policy uses the common horizon/fill-model checks, and seeded replay cash/PnL reconciles. |
| Forward law | Zero-risk quadratic quoting matches the static law. Initial transition rates agree with direct greedy quotes. A large inventory-independent value shift preserves the probability law and every reward total. Mismatched configurations and overriding unsupported subclasses remain rejected. |
| Error diagnostics | Exact analytic values produce zero errors; a constant value shift changes value error without changing quotes; probability weighting, regions, worst-query coordinates, and lattice/configuration parity are checked. |
| CLI | Effective configurations, zero terminal cost, paired samples, forward diagnostics, separate timings, sampled tables, complete file sets, deterministic repeatability, and invalid-input preservation are verified. A larger first size that cannot trade no longer prevents plotting an admissible size. A zero-arrival study exports its undefined weighted quote error without failing. |

## Final pull-request review

The review covered the coefficient derivation, execution/forward agreement, comparison weights and boundaries, CLI validation and exports, timing claims, package execution, saved outputs, and source attribution. Two findings were reproduced with failing regression tests before their corrections:

| Finding | Trigger and consequence | Correction and verification |
| --- | --- | --- |
| P2: cancellation changes the evaluated quadratic policy | Adding $10^{16}$ to every $C$ coefficient leaves direct quotes unchanged, but subtracting the rounded full values changes forward probabilities by up to 0.051723 in the regression case. | Form value differences algebraically from $A$ and $B$ so $C$ cancels before evaluation. The regression preserves all probabilities and reward totals to $10^{-12}$ absolute tolerance. |
| P2: zero-arrival comparison cannot render | All arrival rates zero makes occupation-weighted quote RMSE undefined. Passing its `None` value to the bar plot aborts an otherwise valid CLI run. | Preserve JSON `null`, omit the undefined bar, and label it `N/A`. The end-to-end regression verifies successful export, undefined error, and zero forward fills. |

Both findings are resolved. The full suite, lint, formatting, and package build were rerun after the fixes. No additional blocking findings remain; the scientific scope and limitations below still apply.

## Observed findings

In the baseline, the numerical policy's forward objective is 28.931602609 and the quadratic policy's is 28.886480588, a gap of 0.045122021 (about 0.16%). The proxy's initial value is 29.497170441, compared with numerical correction 28.932661684. Value-proxy accuracy and actual greedy-policy performance must therefore be reported separately.

The baseline maximum quote error is 0.702346832 currency/unit, while reference-occupation-weighted RMSE is 0.051709000. Tightening the cap from 40 to 20 increases occupied RMSE to 0.503462278. Forward objectives become 23.852331005 and 22.724352352, a gap of 1.127978653 (about 4.73%). The 256-seed paired objective difference in that case has approximate 95% interval [-3.525981, -0.961013].

The largest tight-cap error is a one-unit bid from zero inventory around time 0.69375. At zero inventory both twenty-unit directions are admissible; moving to one unit removes the twenty-unit bid. The value proxy omits those capacity indicators. This gives a concrete mechanism consistent with the observed central-inventory error, while the study does not decompose all error into boundary omission versus Hamiltonian expansion.

Each case records numerical reference refinement from 1200 to 2400 steps. Maximum initial quote changes are approximately $0.9\times10^{-4}$ to $1.4\times10^{-4}$, much smaller than the observed maximum approximation errors. These differences are convergence evidence, not rigorous bounds. Timing measurements retain their actual platform, queries, warm-ups, repetition count, and duration range. No universal per-quote speedup is asserted.

## Review and scope

The coefficient equations map to BEGV Section 3 with the project's per-unit Hamiltonian normalization, symmetric side arrivals, size/flow weights, and drift convention. The zero terminal condition is explicit. The numerical reference and actual execution enforce finite caps; the polynomial derivation follows the source's unbounded-inventory approximation. The four cases are independently specified synthetic experiments, not a reproduction of the paper's two-asset figures.

Shared quote-context validation was factored only after introducing a second value-based policy. The forward evaluator still accepts only explicit concrete policy types, independently derives transitions from numerical values or quadratic coefficients, and preserves probability diagnostics. Core calculations, the experiment CLI, and responsibility-based tests remain separate. No network calls, credentials, permissions, external services, or global mutable state were added. Export validation and rendering complete before writes; filesystem write failures remain nontransactional.

Remaining work includes the two-bond covariance benchmark, published multi-asset figure comparisons, service-target methods, a broader robustness study, and the final Streamlit integration.
