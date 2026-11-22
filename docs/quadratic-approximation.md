# Single-bond quadratic approximation

This implements a one-dimensional specialization of BEGV2021, Section 3, equations (9) to (12), with the marked request sizes, drift, and per-unit execution costs used by this project. The extended framework is in Section 5. The collected source is [arXiv:1810.04383v5](https://arxiv.org/abs/1810.04383v5), a 2022 revision of the paper cited as 2021. The source PDF and checksum remain in [the paper collection](../papers/README.md).

The comparison is an independently specified single-bond study. The [two-bond benchmark](two-bond-benchmark.md) now implements the source's two-asset example and selected published approximation-marker comparisons separately. The approximation method is attributed to BEGV; our deliverables are implementation, verification, controlled comparisons, and limitations.

## Hamiltonian expansion and coefficients

Use the expected-wealth Model B objective and [the common units and accounting](model-contract.md). The value correction is approximated by

$$
\widehat\theta(t,q)=-A(t)q^2-B(t)q-C(t).
$$

For each size $z$ and flow $\tau$, expand the per-unit logistic Hamiltonian around its known per-unit flow cost:

$$
H_z(c_\tau+p)\approx H_z(c_\tau)+H'_z(c_\tau)p+
\frac12H''_z(c_\tau)p^2.
$$

Our $H$ excludes both arrival rate and size. BEGV's Hamiltonian includes its execution-intensity scale. The sums below include $\lambda_z\pi_\tau$ exactly once. For the logistic optimizer, write $x=W_0(e^{-\alpha-\beta p-1})$. Then

$$
H(p)=\frac{x}{\beta},\qquad H'(p)=-\frac{x}{1+x},\qquad
H''(p)=\frac{\beta x}{(1+x)^3}.
$$

Define scalar aggregates

$$
D=\sum_{z,\tau}\lambda_z\pi_\tau z H''_z(c_\tau),\qquad
E=\sum_{z,\tau}\lambda_z\pi_\tau z^2 H'_z(c_\tau),
$$

$$
F=\sum_{z,\tau}\lambda_z\pi_\tau z^3 H''_z(c_\tau),\qquad
G=\sum_{z,\tau}\lambda_z\pi_\tau z H_z(c_\tau),\qquad
R=\frac12\gamma\sigma^2.
$$

For a bid and ask the inventory-only slopes are $A(2q+z)+B$ and $A(-2q+z)-B$. Expanding their Hamiltonians, adding the two sides, and matching coefficients of $q^2,q,1$ gives the following equations in backward time $u=T-t$. Dots denote derivatives of $A(T-u),B(T-u),C(T-u)$:

$$
\dot A=R-4DA^2,\qquad
\dot B=-\mu-4DAB,\qquad
\dot C=-\left(2G+2EA+FA^2+DB^2\right).
$$

The initial condition in backward time is $(A,B,C)=(0,0,0)$, corresponding to $\widehat\theta(T,q)=0$. With $D>0,R>0$, the scalar curvature has the independent closed form

$$
A(T-u)=\sqrt{\frac{R}{4D}}\tanh\left(\sqrt{4DR}\,u\right).
$$

With no arrivals, $\widehat\theta(t,q)=(T-t)(\mu q-Rq^2)$. With zero risk and drift, $A=B=0$ and $\widehat\theta=2G(T-t)$, so the quote map recovers static cost-aware quotes. A finite-cap numerical reference can still value capacity in that case.

Dimensions provide another check: $A$ has currency per squared asset unit, $B$ currency per asset unit, and $C$ currency. The terms in $\dot C$ all have currency per time. First/second Hamiltonian derivatives are tested against independent finite differences, including an exact hand-worked case.

## Quote extraction and boundaries

The approximate policy applies the exact logistic optimizer to

$$
p^b=c_\tau+A(2q+z)+B,\qquad p^a=c_\tau+A(-2q+z)-B.
$$

It uses current time, inventory, request size, and flow. The replay contract rejects horizon/fill-model mismatches and supplies no future price or execution draw. The forward evaluator explicitly supports the new concrete policy type and independently forms its algebraic value differences from $A$ and $B$. Cancelling the inventory-independent $C$ before floating-point evaluation prevents large common value totals from changing the evaluated policy. Overriding subclasses remain unsupported.

BEGV derives the quadratic equations after discarding the inventory-boundary indicators. The value proxy therefore omits hard-cap capacity effects. Both replay policies nevertheless enforce the same cap and admissible request sizes. Comparing their policy objectives is a matched execution experiment; comparing their value functions also measures the approximation's boundary assumption.

The approximation requires zero terminal cost. Our earlier absolute terminal charge $\nu|q|$ cannot be represented exactly by three quadratic coefficients. The comparison has its own zero-cost scenario and rejects a nonzero terminal charge explicitly. Existing scenarios retain their declared charges.

The coefficient solver uses adaptive DOP853 with relative/absolute tolerances $10^{-10}/10^{-12}$. It stores three coefficients at the reference time points and linearly interpolates them for finite-horizon quoting. It does not require an inventory value grid. Stored arrays are copied into immutable buffers. The time-point count is an output/interpolation resolution for this solver; the numerical reference uses it as an explicit Euler step count.

## Comparison design

Run from the repository root:

```bash
uv run --locked python -m mtp.cli.compare_approximation
uv run --locked python -m mtp.cli.compare_approximation --seed 42 --output-dir /tmp/mtp-approximation
```

[The base scenario](../configs/quadratic-comparison.json) uses sizes 1/5/20, per-side rates 50/20/5, volatility 1, zero flow costs, and generic currency/asset units. [The study settings](../configs/approximation-study.json) declare risk aversion 0.1, step 1, 2400 reference steps, 256 paired seeds per case, and seven timing repetitions. Cases set the effective horizon, drift, and cap explicitly:

| Case | Horizon | Drift | Cap |
| --- | --- | --- | --- |
| Baseline | 1 day | 0 | 40 units |
| Tight capacity | 1 day | 0 | 20 units |
| Short horizon | 0.1 day | 0 | 40 units |
| Positive drift | 1 day | 0.2 currency/unit/day | 40 units |

The effective market, dealer, and control configuration is saved for every case. Each case has its own numerical-reference refinement from 1200 to 2400 steps. Both policies reuse the same RFQ tape within every seed. Common seed numbers across different cases do not turn those cases into independent experiments.

Error metrics use all reference time/inventory points and every admissible side/size/flow. Uniform RMSE gives each configured mark and admissible grid point equal weight. Reference-occupation-weighted value RMSE integrates $\sum_q m_q(t)(\widehat\theta-\theta)^2/T$. For quotes, the squared-error integral is weighted by $m_q(t)\lambda_z\pi_\tau$ and divided by the corresponding admissible opportunity-rate integral. A zero arrival rate makes that weighted quote metric undefined: exports retain `null` and the plot labels the missing bar `N/A`. The occupation law must share the reference lattice.

The report also records maxima for source inventory $|q|\le Q/2$, source inventory $|q|\ge0.75Q$, and times $t\ge0.9T$, plus the exact query producing the overall maximum. The interior classification describes the source inventory: a large request can still reach the cap from an interior state.

Value error, quote error, and policy performance are distinct. An inventory-independent error in $C$ changes the value estimate without changing quotes. Expected policy PnL and risk objective are calculated by the forward law, with Monte Carlo mean and paired-difference intervals as independent replay checks. Intervals are approximate marginal Student intervals, with no simultaneous-coverage or profitability guarantee.

## Performance and reproducibility

The first configured case is benchmarked on the same process/machine. Each measurement uses one warm-up and the declared number of repetitions, recording median/minimum/maximum seconds. Solve timing includes each solver's requested output table. Quote timing uses the same recorded batch of up to 128 admissible queries for both solutions. The report records platform, Python, source fingerprint, queries, and stored value/coefficient array bytes. Array bytes are not total process memory.

All research outputs are deterministic under the locked environment except `timings.json`, which intentionally records measured durations. Timings are separate from `summary.json`. The [saved comparison pack](../results/approximation-comparison/README.md) contains quote curves, sampled value/coefficient tables, every path's metrics, error summaries, and plots. Numerical checks and repeatability are documented in [the verification record](reviews/quadratic-approximation.md).

A faster coefficient solve does not establish faster end-to-end trading or per-quote evaluation. The saved measurements, accuracy gaps, and model assumptions must be reported together. The [two-bond benchmark](two-bond-benchmark.md) extends the reference and approximation to covariance-aware inventory control.
