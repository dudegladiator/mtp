# Raw hit-ratio targeting

This implements the single-bond, single-aggregate-tier mechanism in BC2026, *Bond Market Making with a Hit-Ratio Target*, collected as `2604.20406v2`. Source equations (6) to (19) define the instantaneous size-weighted target, quadratic penalty, dualization, and exact control. Section 2.3 gives the quadratic value approximation and its nonlinear dual refinement. Source methods are attributed to BC2026 and BEGV. The saved experiment is independently specified and does not claim to reproduce BC2026's numerical figures.

## Objective, units, and denominator

Index the configured side/size/flow marks by $j$. The single target aggregates the declared flows within one tier; it does not impose separate tier targets. Let $a_j=z_j\lambda_j$, where $\lambda_j$ includes the flow probability, and $W=\sum_j a_j>0$. For admissible marks $I(q)$,

$$r(t,q)=\frac{\sum_{j\in I(q)}a_j f_j(\delta_j(t,q))}{W}.$$

The denominator includes all original RFQ opportunities, including inventory-blocked requests. The objective is marked terminal wealth minus the declared terminal charge and the running costs

$$\int_0^T\left(\frac\gamma2\sigma^2q_t^2+\frac{\kappa W}{2}(r(t,q_t)-r^*)^2\right)dt.$$

The preferred target satisfies $0<r^*<1$ and strength $\kappa\ge0$. This is a soft, two-sided penalty, not a guaranteed minimum hit ratio or a penalty applied to a realized end-of-path ratio. $W$ has quantity/time units; $\kappa$ has price units so the penalty has currency/time units. Inventory risk $\gamma$ retains inverse-currency units. BC2026's $\phi$ maps to this project's $\gamma$.

The generic exact grid retains the existing absolute terminal charge convention; the comparison uses zero terminal cost, matching BC2026's selected numerical setting. BC2026's nonzero terminal coefficient would instead multiply covariance-weighted squared inventory and is not implemented by relabelling the existing absolute charge.

## Exact scalar dual control

The per-unit continuation/cost slope is

$$p_j=c_j+\frac{\theta(t,q)-\theta(t,q+s_jz_j)}{z_j}.$$

Our logistic Hamiltonian $H_j$ excludes both rate and size, unlike BC2026 equation (14). Therefore the joint target Hamiltonian is

$$\inf_\xi\left\{\sum_{j\in I(q)}a_jH_j(p_j-\xi)
+W\left(\frac{\xi^2}{2\kappa}-\xi r^*\right)\right\}.$$

Its unique first-order root for $\kappa>0$ is

$$F(\xi)=\frac\xi\kappa+r(\xi)-r^*=0,\qquad
\delta_j^*=\widetilde\delta_j(p_j-\xi),$$

where $r(\xi)=\sum_{j\in I}a_j[-H'_j(p_j-\xi)]/W$. Since $H''_j\ge0$, $F'(\xi)=1/\kappa+\sum_{j\in I}a_jH''_j/W>0$. With statewise capacity $r_{\max}=\sum_{j\in I}a_j/W$, the root lies in

$$[\kappa(r^*-r_{\max}),\ \kappa r^*].$$

The solver uses safeguarded Newton updates within that bracket and requires dimensionless residual at most $10^{-11}$. It supports batched state/time menus. For zero strength the dual is exactly zero and the ordinary independent logistic optima are used. When every request is blocked, service is zero and the Hamiltonian is $-\kappa W(r^*)^2/2$; blocked quote offsets are undefined, not executable quotes.

Offsets are signed and unconstrained as in the source. Negative offsets improve the client price through mid; no additional bid/ask noncrossing constraint is imposed. A strong service preference can therefore make expected cash PnL negative.

For verification, transform each active logistic fill probability to $x_j\in(0,1)$, so $\delta_j(x_j)=[\log((1-x_j)/x_j)-\alpha_j]/\beta_j$. Its revenue satisfies $(x_j\delta_j(x_j))''=-1/[\beta_jx_j(1-x_j)^2]<0$. The joint objective is concave in fill probabilities. Tests compare its direct numerical maximizer with the scalar-dual solution and check the primal/dual objective identity.

## Numerical value function and approximation

`solve_service_control` applies monotone explicit Euler to the inventory HJB, inserting the exact joint target Hamiltonian at every time/inventory state. It preserves hard limits and requires $\Delta t\,\text{total RFQ rate}\le1$. The optimized Hamiltonian's value derivative is still given by bounded fill intensities, so the same conservative step restriction applies. Zero strength delegates to the existing numerical reference and reproduces its value table exactly.

The quadratic proxy uses the existing convention $\widehat\theta=-a q^2-bq-C$. BC2026 uses $-A_{\rm BC}q^2/2-C$, hence $A_{\rm BC}=2a$. Reuse the one-side moments $D,E,F,G$ from [the quadratic derivation](quadratic-approximation.md), and define

$$L=\sum_{z,\tau}\lambda_z\pi_\tau z H'_z(c_\tau),\qquad
J=\sum_{z,\tau}\lambda_z\pi_\tau z^2H''_z(c_\tau).$$

For symmetric side primitives, the quadratic-Hamiltonian closure is

$$\bar\xi=\frac\kappa{1+2\kappa D/W}
\left(r^*+\frac{2(L+Ja)}W\right).$$

In backward time $u=T-t$ the coefficient equations are

$$\dot a=\frac\gamma2\sigma^2-4Da^2,\qquad
\dot b=-\mu-4Dab,$$

$$\dot C=-(2G+2Ea+Fa^2+Db^2)+\left(D+\frac W{2\kappa}\right)\bar\xi^2.$$

The terminal coefficients are zero. DOP853 uses relative/absolute tolerances $10^{-10}/10^{-12}$. Known per-unit costs are handled by expanding around $c_\tau$; the source's selected zero-cost, zero-drift setting is a special case. Zero strength delegates to the existing quadratic solver without dividing by strength.

The quadratic *policy* uses the exact nonlinear dual response with the proxy's continuation slopes and actual admissibility, as suggested in BC2026 Section 2.3. The archived $\bar\xi(t)$ is an approximate, inventory-independent closure, not the executed nonlinear dual. Its derivation omits boundary indicators, while execution includes them. The proxy value must not be reported as an achieved objective.

## Forward evaluation and replay accounting

`HitRatioPolicy` quotes from either target-aware solution using the current time, inventory, request mark, and configured model. The existing context checks apply. Target solutions require this wrapper so forward evaluation cannot accidentally treat their quotes as uncoupled risk-only controls.

Both `evaluate_policy` and `run_simulation` accept an optional `service_target`. A target policy defaults to its own target; an explicit conflicting target is rejected. A risk-only baseline can be evaluated under the same target. Comparing objectives without charging that baseline the same service penalty would be invalid. The later [quality extension](quality-targeting.md) adds an explicit `evaluation_target` override for cross-policy scoring, while retaining the strict `service_target` contract and unchanged quotes/cash.

The forward evaluator integrates probability, cash rewards, inventory exposure, and expected statewise service penalty using DOP853. Replay integrates instantaneous service and penalty with five-point Gauss-Legendre quadrature, splitting at every RFQ and policy interpolation knot. The latter is checked against independent adaptive quadrature. Running service costs change the reported objective, never cash, fills, or cash-PnL reconciliation.

The expected penalty integrates $\mathbb E[(r-r^*)^2]$, not $(\mathbb E[r]-r^*)^2$. It cannot generally be reconstructed from the reported mean service alone. The construction-value comparison plots only the target numerical value and target quadratic proxy; the risk-only construction value uses a different objective. The baseline's achieved payoff is evaluated under the common target in the forward and replay comparisons.

Reports distinguish:

- The configured preferred target $r^*$.
- The statewise instantaneous expected service $r(t,q)$.
- A path's time average of $r(t,q_t)$ and its expectation under the forward law.
- Realized filled/requested volume on each path, undefined when requested volume is zero.
- Mean defined path ratios and their undefined-path count.

Because $W$ is constant here, forward expected time-average service equals expected filled volume divided by $WT$. It need not equal the mean realized path ratio. Marginal Student intervals use independent paths as samples; paired differences reuse the same RFQ, price, and execution draws. They are approximate finite-budget intervals, not simultaneous-coverage guarantees.

Service evaluation supports the explicit built-in price-independent policies. Arbitrary cash/price-dependent overrides cannot be evaluated from an inventory-only path and are rejected when target evaluation is requested. Existing simulation calls without a service target retain their prior behaviour and output fields.

## Declared experiment

```bash
uv run --locked python -m mtp.cli.compare_hit_ratio
uv run --locked python -m mtp.cli.compare_hit_ratio --seed 42 --output-dir /tmp/mtp-hit-ratio
```

[The scenario](../configs/hit-ratio-scenario.json) declares generic currency/asset units, horizon 1 day, volatility 1, zero drift/costs, sizes 1/5/20, per-side rates 5/2/0.5, cap 20, and zero terminal charge. Thus $W=50$ asset units/day. [The study](../configs/hit-ratio-study.json) uses risk aversion 0.03, inventory step 1, 240 reference steps with 480- and 960-step refinements, 128 shared seeds per case, targets 0.1/0.3, and strengths 0/5/20. Each refinement compares adjacent levels at aligned times on the same inventory lattice, reporting value, initial quote, and initial service changes.

The three policies are the numerical risk-only baseline, numerical target control, and quadratic-value target control. Every case applies its common target and risk penalty to all three policies. Data, configurations, root residuals, reference refinement, initial value estimates, quote/value approximation errors, expected outcomes, path samples, paired differences, figures, and separate observed runtimes are saved in [the result pack](../results/hit-ratio-comparison/README.md).

BC2026's missing numerical volatility, price/notional normalization, discretization details, and stationary-policy interpretation remain open source inputs. This experiment implements and verifies the mechanism; source-figure reconstruction and controlled heterogeneous-flow experiments are subsequent work. Streamlit integration remains later work.
