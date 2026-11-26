# Quality-adjusted hit-ratio targeting

This implements the one-tier weighted service mechanism in Bouna Niang, *Quality-Adjusted Hit-Ratio Targeting in Corporate Bond Market Making*, arXiv 2605.30643v1 (N2026), equations (13) to (24). The [pinned PDF](../papers/niang-2026-quality-adjusted-hit-ratio-v1.pdf) has SHA-256 `3138baef98758fe3693caacf80059165896b3f56162bbefc62a0ab2bb9951c37`. Its page 4 defines exponential residual-cost weights and weighted requested volume; pages 5 and 6 give the objective and exact dual. The [raw mechanism](hit-ratio-targeting.md) follows Barzykin and Ciceri (BC2026).

The implementation uses one bond, one aggregate target spanning two flows, and fixed nonnegative per-flow weights across request sizes and sides. It is a declared synthetic mechanism, not a replication of the larger 20-bond source experiment. Credit alpha, style-aware warehousing, learned markouts, and weighted quadratic approximation are outside this study.

## Weighted service and actual economic costs

For mark $i$ (side, size and flow), let $a_i=z_i\lambda_i\pi_i$ be original requested-volume intensity and $I_i(q)$ inventory admissibility. The convenience factory uses

$$w_i=\exp(-s c_i^{\mathrm{estimate}}),\qquad s\geq0.$$

`QualityTarget` also accepts a named immutable tuple of fixed weights. Weights must be finite and nonnegative, match all market flow names, and yield positive weighted opportunity intensity. A zero-weight flow may still trade for economic profit. Weights do not depend on the quote offset. The sensitivity $s$ has inverse-cost units and is distinct from inventory-risk aversion.

The original weighted denominator and statewise service are

$$W_Q=\sum_i a_iw_i,\qquad h_Q(t,q)=\frac{\sum_i a_iw_i I_i(q)f_i(\delta_i(t,q))}{W_Q}.$$

Blocked requests remain in $W_Q$. They reduce attainable service instead of disappearing from the denominator. The statewise capacity is $\sum_i a_iw_i I_i(q)/W_Q$. Raw service uses the same definition with unit weights and $W=\sum_i a_i$.

The objective is

$$J_Q=\mathbb E[\mathrm{net\ marked\ PnL}]-\frac{\gamma_I\sigma^2}{2}\mathbb E\int_0^Tq_t^2dt-\frac{\kappa W_Q}{2}\mathbb E\int_0^T(h_Q(t,q_t)-h_*)^2dt.$$

Actual residual costs are charged once per filled unit in cash and forward rewards. They are not multiplied by quality weights. Quote slopes include estimated costs, with the existing separation between model estimates and the actual execution market. This study gives all policies identical, correct cost information.

## Exact scalar dual

Let $p_i$ include the continuation-value slope and estimated residual cost, and define $H_i(p)=\sup_\delta f_i(\delta)(\delta-p)$, leaving intensity in $a_i$. The constrained mark contributes $a_i I_i(q)H_i(p_i-w_i\xi)$ to the dual objective:

$$L(\xi)=\sum_i a_iI_i(q)H_i(p_i-w_i\xi)+W_Q\left(-\xi h_*+\frac{\xi^2}{2\kappa}\right).$$

For $\kappa>0$, solve

$$F(\xi)=\frac{\xi}{\kappa}+h_Q(\xi)-h_*=0,\qquad F'(\xi)=\frac1\kappa+\frac{\sum_i a_i I_i(q)w_i^2H_i''(p_i-w_i\xi)}{W_Q}>0.$$

The existing safeguarded Newton solver therefore remains scalar. Its bracket is $[\kappa(h_*-\mathrm{capacity}),\kappa h_*]$. Both the shifted quote argument and the extra weight in the derivative matter. The primal Hamiltonian retains unweighted cash reward, then subtracts the weighted service penalty. Independent concave optimization in fill probabilities verifies the maximized value and quotes, including blocked marks.

`solve_service_control` reuses the finite-inventory HJB with this generalized Hamiltonian and the existing hard limits and terminal condition. The numerical policy uses `HitRatioPolicy`; a separate parallel policy hierarchy is unnecessary. The existing raw quadratic closure has not been derived for weighted targets, so `solve_service_quadratic` rejects `QualityTarget` explicitly.

## Reduction checks

| Case | Required behavior |
| --- | --- |
| Every weight equals one, including factory sensitivity zero | Raw dual, quote offsets and numerical HJB values are recovered |
| Zero target strength | The corresponding cost-aware numerical risk-only solution is recovered |
| Every weight equals a common positive constant $c$ | Service equals raw service, but the penalty equals the raw penalty at strength $c\kappa$ |
| Some flow weights equal zero | Those flows leave the service numerator/denominator, while their actual economic reward remains |
| All marks blocked | Service and capacity are zero, $\xi=\kappa h_*$, and the Hamiltonian is $-\kappa W_Qh_*^2/2$ |

Uniform rescaling of weights does not preserve the objective at fixed strength. The output reports actual weights and weighted requested volume so this normalization effect remains visible.

## Shared evaluation without changing quotes

The existing `service_target` argument retains its strict contract: a target policy infers its construction target and rejects a conflicting explicit value. The new optional `evaluation_target` explicitly selects a scoring criterion independently of construction. It changes the service integrals and objective, never the policy's quotes, fills, costs, cash, or inventory. Unsupported price/cash-dependent policy overrides remain rejected.

The comparison constructs cost-aware risk-only, raw-target and quality-target policies on the same actual market. All three are evaluated under the same quality target within a case. Their construction targets are saved separately. This avoids comparing three differently defined objective values.

For quality scoring, `time_average_instantaneous_service` denotes quality-adjusted service and `raw_time_average_instantaneous_service` reports raw service. `service_measure` and `service_weights` identify the scoring convention. Forward `ratio_of_expected_volumes` remains raw. Physical per-flow requested volumes and service denominators remain unchanged.

Forward evaluation weights the statewise service rate, integrates its squared deviation, and retains unweighted cash rewards. The expectation of squared deviations differs from a penalty applied to mean service. Under constant intensities and weights, expected time-average quality service also equals weighted expected filled volume divided by $T W_Q$.

Replay reports both expected service integrals and realized filled/requested ratios. The realized quality ratio uses weighted requests on that path, including blocked requests. A zero weighted realized denominator is `null`, even when the market's expected $W_Q$ is positive. Undefined ratios are counted separately in the study rather than set to zero. Mean path ratios and expected time-average service are different estimands.

## Controlled study and reproducibility

```bash
uv run --locked python -m mtp.cli.compare_quality
```

The [scenario](../configs/quality-scenario.json) retains the one-day 1/5/20 request ladder, rates 5/2/0.5 per side, equal flow probabilities, volatility 1, inventory cap 20, zero drift/terminal charge, and risk aversion 0.03. Actual low/high per-unit costs are 0/0.8. The [study](../configs/quality-study.json) uses preferred service 0.2, strengths 0/5/20, quality sensitivities 0/1/3, 240 HJB steps and adjacent 480/960-step refinements. It uses 128 shared independent path seeds per case, 2026 to 2153.

All policies receive the same cost and drift information. Paired differences are formed within each shared RFQ tape, with Student 95% intervals over independent paths. The initial 32 seeds at sensitivity 3/strength 20 were a variance pilot: paired common-objective standard error was 0.7033, suggesting a 128-path interval half-width around 0.70. The fixed budget does not guarantee a positive or precise result. All cases, negative estimates and intervals containing zero are retained; intervals are marginal across dependent cases/metrics.

The command exports effective inputs, common scores, per-flow accounting, expected and realized service, paired uncertainty, initial quote curves, dual residuals, refinement diagnostics, environment, source fingerprint and separate single-run timings. Computation and rendering complete before exports are written. The [saved results](../results/quality-comparison/README.md) and [verification](reviews/quality-targeting.md) record observed results.

Preferred targets and penalty strengths are fixed in these experiments, while attained service differs. Sensitivity also changes both the quality metric and $W_Q$. Results must not be interpreted as a matched-service advantage or as exact reproduction of the source's larger tables. The separate [matched-service study](service-frontiers.md) calibrates attained quality service and adds compact robustness experiments.
