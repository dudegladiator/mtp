# Two-bond covariance benchmark

This implements the two-asset Model B example in BEGV2021 Section 6 and a separate synthetic correlation experiment. The version-pinned source is `1810.04383v5`, a 2022 revision of the paper cited as 2021. Methods and approximation formulas are attributed to BEGV. Implementation, verification, graphical extraction, and controlled comparisons are this project's work.

## Model and reference equation

Let $q=(q_1,q_2)^\top$ and $\Sigma_{ij}=\rho_{ij}\sigma_i\sigma_j$. Running inventory risk is $\gamma q^\top\Sigma q/2$, with drift reward $\mu^\top q$. Dealer bids increase inventory and asks decrease it. RFQ opportunities and flow types remain independent across assets; covariance couples the risk objective. Reference prices need not be simulated to solve this price-independent reduced control problem.

In backward time $u=T-t$, the reference equation is

$$
\partial_u\theta=\mu^\top q-\frac\gamma2q^\top\Sigma q+
\sum_{i,z,\tau,s}\mathbf1_{\{q+sze_i\in\mathcal Q\}}
\lambda_{i,z}\pi_{i,\tau}z
H_{i,z}\left(c_{i,\tau}+\frac{\theta(q)-\theta(q+sze_i)}z\right).
$$

Here $s=+1$ for bids and $s=-1$ for asks. The terminal correction is zero and $\mathcal Q=[-Q_1,Q_1]\times[-Q_2,Q_2]$ on exact decimal lattices. Existing `MarketConfig`, `SizeBucket`, `Flow`, and logistic quote calculations are reused. Single-bond public interfaces and solvers are unchanged.

The reference uses implicit Euler and damped sparse Newton iteration. For residual $r=v-v_{\rm previous}-\Delta u\,F(v)$, convergence requires every component to satisfy

$$|r_j|\le 10^{-8}+10^{-10}\max(|v_j|,|v_{{\rm previous},j}|).$$

The reported maximum scaled residual is therefore at most one. Up to 30 Newton updates are permitted; backtracking halves the update until the fixed-scale residual decreases. Failure to converge raises an error. The Jacobian has positive diagonal and nonpositive off-diagonal entries, with diagonal dominance margin one, since $-H'(p)$ is the optimal fill probability. The reference has no explicit-Euler arrival-rate step restriction, but time refinement remains necessary for accuracy.

## Matrix approximation

Use $\widehat\theta=-q^\top A q-B^\top q-C$, with symmetric $A$. For each asset define $D_i,E_i,F_i,G_i$ by the [single-bond sums](quadratic-approximation.md). Write $D=\operatorname{diag}(D_1,D_2)$ and $a=\operatorname{diag}(A)$. Expanding both side Hamiltonians and matching coefficients gives

$$
\dot A=\frac\gamma2\Sigma-4ADA,\qquad
\dot B=-\mu-4ADB,
$$

$$
\dot C=-\left(2\sum_iG_i+2E^\top a+F^\top a^{\circ2}+B^\top DB\right).
$$

Dots denote backward time and all terminal coefficients are zero. DOP853 uses relative/absolute tolerances $10^{-10}/10^{-12}$. Internally $A_{ij}h_ih_j$ and $B_ih_i$ are integrated, where $h_i$ is the inventory step. This puts coefficient absolute tolerances in currency units and avoids overwhelming tiny physical curvature coefficients in the paper's large quantity units. Returned coefficients retain physical units.

The exact greedy quote uses the per-unit slope

$$p_i^s=c_{i,\tau}+2s(Aq)_i+zA_{ii}+sB_i.$$

The constant $C$ cancels algebraically. Both solvers reject inadmissible execution requests. The polynomial derivation omits capacity indicators. Its values can therefore differ substantially near capacity transitions, and its value estimate is not an achieved policy payoff. Positive covariance generally makes a long position in the other bond increase the bid offset, reducing willingness to buy more correlated exposure. Negative covariance reverses that effect. With diagonal covariance, independent opportunities, and rectangular caps, values separate into the sum of two single-bond problems.

## Experiments and source comparison

```bash
uv run --locked python -m mtp.cli.compare_two_asset
uv run --locked python -m mtp.cli.compare_two_asset --config configs/begv-two-bond.json --output-dir results/begv-two-bond
```

The [synthetic configuration](../configs/two-bond-comparison.json) varies correlation through $-0.5,0,0.5$, with zero drift, volatilities $(1,0.7)$, caps $(4,4)$, and 80/160/320 time steps. The [source configuration](../configs/begv-two-bond.json) preserves the following published units and rounded probabilities:

| Input | BEGV Section 6 |
| --- | --- |
| Initial prices; drift; volatility | $(100,100)$ euros; $(0.1,-0.1)$ euros/day; $(1.2,0.6)$ euros/square-root day |
| Covariance; risk aversion; horizon | $\left(\begin{smallmatrix}1.44&0.36\\0.36&0.36\end{smallmatrix}\right)$; $8\times10^{-6}$ per euro; 7 days |
| Logistic intercept/slope | 0.7 and 30 per euro for both assets |
| Arrival rates | 30 opportunities/day per side and asset, split by size probabilities |
| Sizes and probabilities | $(6250,12500,18750,25000)$ assets; $(0.534,0.350,0.097,0.019)$ |
| Caps; steps; primary grid | $(75000,300000)$ assets; $(6250,6250)$ assets; $101\times25\times97$ time/inventory points |
| Terminal correction; flow costs | Zero; one tier with zero transaction costs |

The source's 100 time steps are refined to 200 and 400 steps on the same inventory lattice. Refinement compares complete value tables at shared times and all admissible initial quotes. It does not prove a spatial or boundary-independent error bound. The published spatial grid is retained for comparison; finer states would require an interpolation convention because request sizes remain fixed jumps.

Twenty-four selected size-12500 circle centers were extracted from Figures 8 to 11: twelve numerical-reference circles and twelve quadratic-approximation circles. PDF bytes, marker bytes, tick calibration, vector drawing indices, and graphical uncertainty are recorded in [the extraction data](../data/begv-2021/README.md). Both the PDF and marker checksums are verified before the source command runs. All selected requests fit the execution limits. Reconstructed curves plot admissible quotes, while the paper also displays unconstrained approximation markers outside that domain. Agreement with the selected markers does not establish agreement with every published curve or the source's Monte Carlo PnL figures.

## Outputs and interpretation

Each run exports the effective configuration, full-grid/time maximum and uniform RMSE errors, worst quote coordinates, numerical residuals, time refinement, initial quote slices, initial value grids, coefficient tables, source-marker errors, and three figures. Quote RMSE weights every configured admissible mark and time/inventory point equally. It is not an occupation-weighted error or a measure of achieved trading performance. Cross-inventory additivity error is reported for every case and should vanish in the diagonal-covariance reduction.

A request can fit the full inventory domain while being blocked at zero inventory. If a plotted zero-inventory slice contains no admissible bids, the panel states that no bid is available on that slice. Other valid slices and the numerical diagnostics are still exported.

`timings.json` records separately measured median/minimum/maximum solve durations after the initial same-grid solve, platform, source fingerprint, repetition count, and stored array bytes. Reference timing includes the full value table and Newton iterations; approximation timing includes the requested coefficient table. Refinement solves, plotting, and package startup are excluded. Stored bytes are not total process memory. Timing data is intentionally variable; the other eight exported files are deterministic under the locked environment.

The [synthetic result pack](../results/two-bond-comparison/README.md) and [source result pack](../results/begv-two-bond/README.md) contain observed results. This bounded benchmark does not add a multi-asset replay engine or reproduce BEGV's 4000-path PnL distributions. The final Streamlit application remains a later integration stage.
