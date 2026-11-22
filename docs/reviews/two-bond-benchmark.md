# Two-bond benchmark verification

Verified on 22 November 2026 with the locked Python 3.12.14 environment, following the merged single-bond quadratic study in PR #6.

## Commands and outcomes

```bash
uv run --locked pytest -q
uv run --locked ruff check src tests
uv run --locked ruff format --check src tests
uv build --out-dir /tmp/mtp-two-bond-dist
uv run --locked python -m mtp.cli.compare_two_asset
uv run --locked python -m mtp.cli.compare_two_asset --config configs/begv-two-bond.json --output-dir results/begv-two-bond
uv run --locked python -m mtp.cli.compare_approximation
uv run --locked python -m mtp.cli.validate_baseline
uv run --locked python -m mtp.cli.solve_inventory
uv run --locked python -m mtp.cli.simulate
```

All **221 tests pass** after the final plot correction. Ruff checks pass and all 46 Python files are formatted. Wheel and source distribution builds pass. No dependencies were added. The single-bond solvers, policies, event engine, accounting, and public interfaces are unchanged.

The built wheel was unpacked outside the repository and both experiment commands were run with explicit configuration paths and the locked runtime dependencies. All eight deterministic files from each command matched the repository exports byte for byte. Timings were excluded intentionally. This verifies package imports and execution, not a clean-machine dependency installation. All six generated figures were inspected, including shared color scales and masked blocked bids.

The existing four saved experiments were regenerated to update their package fingerprint; their numerical summaries are unchanged apart from that fingerprint. Their timing measurements remain intentionally variable. All four paper hashes match the pinned manifest.

## Test-first record and review

The numerical and matrix tests first failed because the two-asset modules did not exist. Comparison tests failed at their missing module. CLI tests failed because the command did not exist. Plot tests then exposed an absent quote surface and unequal numerical/approximation color limits before those corrections. All regression tests were rerun after the fixes.

| Layer | Evidence |
| --- | --- |
| Market and covariance | Two assets and a common horizon are required. Correlation is finite and in $[-1,1]$, including singular positive-semidefinite endpoints. Existing market/flow validation is reused. |
| Analytic reference | No-arrival drift and covariance-risk values match at selected inventory states and every time point. Terminal values are zero. |
| Independent HJB | A separate small-grid DOP853 calculation directly assembles admissible quotes, fill probabilities, and rewards. Implicit Euler error decreases under time refinement. |
| Separability | Diagonal covariance matches sums of independently solved single-bond references under time refinement, and the other bond's inventory leaves its quote unchanged. Matrix coefficients and greedy quotes reduce to the corresponding independent single-bond approximations. |
| Matrix equations | A separate polynomial-Hamiltonian assembly with two sizes, two flows, costs, drift, and nonzero correlation agrees with the coefficient time derivative. |
| Signs and scaling | Covariance sign changes mirror reference values. Matrices remain symmetric and positive semidefinite at correlations -1, -0.5, 0, 0.5, and 1. Cross-inventory bid skew changes sign with correlation. A factor-6250 quantity/price unit conversion preserves physical values and quotes. |
| Contracts | Time, asset, side, lattice, caps, and request validation are checked. Stored arrays cannot be mutated or have write permission re-enabled. Invalid Newton tolerances and deliberately insufficient iterations fail explicitly. |
| Diagnostics | Analytic exact values have zero comparison errors. Shifting only $C$ changes value error without changing quote error. The reported worst quote coordinates reproduce the maximum error. |
| CLI and source data | Effective settings, refinement grids, archive shapes, residuals, separate timings, and deterministic repeatability are checked. Source sizes/probabilities/rates/units/covariance are tested against published inputs. PDF/CSV checksums and configuration matching are required. A changed PDF is rejected without replacing prior exports. |
| Presentation | Quote surfaces match direct quotes, blocked bids are masked, and each numerical/approximation pair shares a color scale. |

The review checked rate/size normalization, dealer-side signs, covariance risk, source and synthetic units, implicit Jacobian signs, Newton convergence, finite-horizon matrix coefficients, boundary omission, error weighting, package imports, output provenance, and source attribution. No unresolved blocking findings remain.

## Scientific conclusions and limits

All 24 selected graphical observations from BEGV Figures 8 to 11 agree within declared graphical uncertainty; they correspond to 20 unique policy/inventory queries. The largest absolute discrepancy is approximately $3.20\times10^{-5}$ euros per asset. This confirms the selected comparisons on the published configuration, not every source ordinate or its Monte Carlo PnL figures.

On the complete source time/inventory grid, maximum approximation quote error is about 0.291909 euros per asset and uniform quote RMSE is about 0.044617. Its worst query is a bond-2 size-6250 bid at inventory $(75000,293750)$ at time zero. Graphical agreement with each policy's own markers and approximation agreement with the numerical policy are separate claims.

Source reference time refinement changes initial quotes by approximately $2.24\times10^{-9}$ and $5.35\times10^{-10}$ euros per asset, while complete value-table changes remain approximately 1300.55 and 669.14 euros. Mature initial quotes are stable, but these figures do not establish that all transient values have converged. The published spatial grid is retained, not independently refined.

The synthetic zero-correlation additivity error is about $8.88\times10^{-16}$ currency. Positive and negative correlation produce mirrored cross-inventory effects. These experiments measure value/quote errors and solve costs. They do not estimate achieved multi-asset PnL, probability-weighted error, or performance in large portfolios.

Core calculations and comparison diagnostics remain separate from CLI orchestration/rendering. Configuration checks and image generation finish before exports are written. Filesystem write failures are still nontransactional. The benchmark adds no network calls, credentials, external-service dependencies, multi-asset replay engine, or Streamlit integration.
