# Baseline validation

This capability checks expected policy outcomes in two separate models: the common synthetic logistic RFQ experiment, and G2017's single-index exponential-intensity Model B. Their units, arrival mechanisms, and result labels remain separate.

## Forward inventory law

For a fixed quoting policy and admissible transition $q\to q+s z$, with $s=+1$ for dealer bids and $s=-1$ for asks, define

$$
a_{q,q+sz}(t)=\lambda_z\pi_\tau f_z(\delta_{z,\tau}^s(t,q)).
$$

Sum rates when several marks lead to the same inventory. The generator has these off-diagonal rates and diagonal $a_{q,q}=-\sum_{q'\ne q}a_{q,q'}$. Starting with a point mass at the dealer's initial inventory, the row probability vector satisfies

$$
\dot m(t)=m(t)A(t).
$$

The implementation assembles incoming/outgoing probability flux directly. Inadmissible transitions have zero fill intensity, while their opportunity rate still contributes to expected blocked requests. There is no clipping, reflection, or probability renormalization to hide numerical errors. Exports record minimum probability and maximum mass error.

Integrate reward rates alongside the law. Spread revenue is $\sum_q m_q\sum_{q'}a_{q,q'}z\delta$, execution cost is the corresponding $zc_\tau$ rate, and inventory exposure is $\sum_qm_qq^2$. Expected price PnL is $\mu\sum_qm_qq$ because these policies are independent of Brownian price innovations. Expected terminal cost is $\nu\sum_qm_q(T)|q|$. Net PnL subtracts execution and terminal costs; the penalized objective additionally subtracts $\gamma\sigma^2/2$ times exposure.

This inventory-only law supports the concrete built-in fixed, static, inventory-grid, quadratic, and hit-ratio policies. The saved baseline-validation study compares the first three; the [approximation study](quadratic-approximation.md) and [service-target study](hit-ratio-targeting.md) evaluate the other policies separately. An arbitrary callable or an overriding subclass could observe cash or price. Only the concrete built-in policy types are accepted; others require an explicit forward-law implementation rather than silently substituting a built-in quote formula. A value-based policy's market, cap, lattice, and terminal cost must match the forward configuration. Value tables are interpolated in time independently of the replay implementation, giving a useful check on the quote/HJB wiring. Optional service evaluation integrates the statewise running penalty under the same target for every compared policy.

`evaluate_policy` uses adaptive DOP853 with relative/absolute tolerances $10^{-8}/10^{-10}$ and a maximum step of $T/60$ in the saved experiment. A second solve uses $T/120$ and $10^{-9}/10^{-11}$. The tests also compare a two-state law against closed-form probabilities, drift, fills, costs, and risk. A 256-seed replay check uses five-standard-error tolerances for stable regression coverage.

The ratio of expected filled volume to expected requested volume differs from the mean realized path hit ratio. The forward output names it `ratio_of_expected_volumes`. Validation compares volume and count expectations directly instead of conflating those ratios.

## Monte Carlo uncertainty

The default experiment replays each of 512 independent seeds through all three policies on the same opportunity tape. It saves every path's metrics and the seed list. Student intervals use sample standard deviation with `ddof=1`, standard error $s/\sqrt{N}$, and the $t_{N-1,0.975}$ quantile. They are approximate 95% marginal confidence intervals for means, not simultaneous coverage guarantees or prediction intervals for individual paths.

Paired control-minus-static intervals use within-seed differences before estimating variance. They preserve the common-randomness design. The sample count is a declared pilot budget, with attained precision shown in the intervals. Increase `--paths` for a desired precision; Monte Carlo error scales approximately as $N^{-1/2}$. No empirical calibration or broad profitability claim follows from this synthetic study.

For the saved default, the inventory HJB correction is 28.8326298645 and its independently evaluated policy objective is 28.8285143403. Their 0.00412 gap is consistent with the earlier first-order HJB time-refinement evidence. Forward integration refinement changes the reported metrics by at most about $2.3\times10^{-6}$, much smaller than simulation sampling error.

## G2017 source-unit benchmark

G2017 Section 6 uses execution intensity $\Lambda(\delta)=Ae^{-k\delta}$ rather than a bounded RFQ fill probability. With a value slope $p$, the Model B maximizer and per-unit Hamiltonian are

$$
\delta^*(p)=p+\frac1k,\qquad H(p)=\frac{A}{k}e^{-1-kp}.
$$

The backward inventory equation is the Model B equation from [the control derivation](inventory-control.md), with this Hamiltonian, one request size, no drift, and no flow cost. The size factor remains outside $H$. The standalone benchmark uses adaptive implicit Radau integration and a cap of four request-size lots, giving nine states. The source used implicit Euler and Newton iteration; our solver is independently chosen and its tolerances are declared.

[The configuration](../configs/gueant-2017.json) retains seconds, dollar face inventory, and upfront dollars per dollar face: $A=9.10\times10^{-4}$/second, $k=1.79\times10^4$, $z=50$ million dollars face, $Q=200$ million dollars face, $\sigma=5.83\times10^{-6}$ dollars per square-root second, $\gamma=6\times10^{-5}$/dollar, and $T=7200$ seconds. These offsets are not yield-spread basis points. The exponential model is not inserted into the RFQ tape as a fill probability.

The collected paper does not specify a numerical terminal cost in Section 6. On 22 November 2026, the arXiv version page and the author's publication page were also checked; no standalone configuration or supplement resolving it was found there. This is a limited search, not proof that no such material exists. We declare zero terminal cost and label the result a published-parameter reconstruction with graphical comparison. A sensitivity run uses $\nu=1/k$.

The 16 Model B circles were extracted from the original PDF's vector graphics, with [coordinates, calibration, and source hash](../data/gueant-2017/README.md). The maximum initial-quote discrepancy is $1.68\times10^{-10}$, below the conservative $4.5\times10^{-6}$ graphical tolerance. Tightening integration and doubling the sample grid changes quotes by at most $5.6\times10^{-13}$. Changing the terminal cost to $1/k$ changes initial quotes by at most $9.1\times10^{-9}$ at this horizon. The agreement does not establish the author's exact terminal convention.

## Commands and artifacts

```bash
uv run --locked python -m mtp.cli.validate_baseline
uv run --locked python -m mtp.cli.validate_baseline --paths 1024 --seed 42 --output-dir /tmp/mtp-baseline-validation
```

The CLI accepts explicit scenario, control, G2017 configuration, and reference-data paths. Reference markers must name a valid dealer side and an admissible inventory quote; invalid indices are rejected before array lookup. The paper plot displays the configured terminal cost. Validation and plot rendering complete before export writes. [Saved results](../results/baseline-validation/README.md) contain all path metrics, the full forward law, confidence intervals, paired comparisons, source marker errors, refinements, and terminal sensitivity. Repeated commands in one locked environment reproduce output bytes.

## Five-minute explanation

1. Explain the dealer's bid/ask directions, spread revenue, and inventory penalty. Use the existing hand-worked accounting example.
2. Show the independent forward law and the Monte Carlo intervals. Explain why agreeing expectations validate the simulator more strongly than one attractive path.
3. Compare static and inventory-aware policies. Explain that reducing risk can improve the penalized objective while reducing raw expected PnL.
4. Show the G2017 circles and computed quotes. State the source units, exponential execution model, independently chosen numerical method, and terminal-cost assumption.
5. Close with the next research question: where a quadratic approximation accurately replaces the numerical grid, particularly near limits and expiry.
