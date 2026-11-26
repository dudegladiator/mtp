# MTP-2 proposal: quality targeting with estimated flow costs

**Status: proposed research, not an implemented robust controller.** The literature check below was performed on 26 November 2026. It narrows the question but does not establish novelty.

## Question and evidence motivating it

Can a dealer retain an economic benefit from quality targeting when flow costs must be estimated and attained service is calibrated without access to true generating costs?

The completed [matched-service study](service-frontiers.md) supplies a controlled starting point. Its [saved results](../results/service-frontiers/README.md) retain neutral and adverse outcomes: equal costs recover identical policies, while overestimated costs largely remove the expected advantage. Those experiments perturb the supplied costs, then match service using actual synthetic reference weights offline. They do not test a deployable procedure for learning costs or calibrating service without that oracle metric.

The proposed contribution is an uncertainty and calibration study around this limitation. Robust market making, filtering and estimated adverse selection are established subjects. A new robustness penalty alone would not justify a novelty claim.

## Primary literature and scope of the check

| Source and version | What was verified | Consequence for this proposal |
| --- | --- | --- |
| Cartea, Donnelly and Jaimungal, *Algorithmic Trading with Model Uncertainty*, SIAM Journal on Financial Mathematics 8 (2017), 635–671, [DOI 10.1137/16M106282X](https://doi.org/10.1137/16M106282X) | The publisher abstract treats ambiguity in arrival rates, fill probabilities and midprice dynamics, with robust quotes and an optimal-control verification result. Full publisher text was access restricted. | Ambiguity-aware market-making control is existing work. Do not describe the proposed cost treatment as the first robust market maker or import its theorems without checking their assumptions. |
| Campi and Zabaljauregui, *Optimal market making under partial information with general intensities*, [arXiv:1902.01157v3](https://arxiv.org/html/1902.01157v3), 16 April 2020; Applied Mathematical Finance 27 (2020), 1–45, [DOI](https://doi.org/10.1080/1350486X.2020.1758587) | Sections 2–3 introduce a filter for hidden intensity regimes and make its distribution part of the control state. Proposition 2.1.2 gives the filtering dynamics. | Learning and quoting can interact. The first experiment below deliberately uses independent pre-period observations; online policy-selected markouts would require a separate observation/filter model. |
| Spooner and Savani, *Robust Market Making via Adversarial Reinforcement Learning*, [arXiv:2003.01820v2](https://arxiv.org/html/2003.01820v2), 8 July 2020; IJCAI-PRICAI 2020 | Sections 2–5 formulate a market-maker/adversary game and distinguish fixed, random episode-level and adaptive adversarial environments. | The timing and information of nature's choices must be explicit. Random parameter sensitivity is not itself an adversarial-control solution. |
| Wang, Ventre and Polukarov, *Robust Market Making: To Quote, or not To Quote*, [arXiv:2508.16588v1](https://arxiv.org/html/2508.16588v1), 7 August 2025; related ICAIF 2023 [DOI](https://doi.org/10.1145/3604237.3626858) | Sections 3–5 consider no-quote and one-sided actions and report quoting ratios. | Quote availability and RFQ fill service are different quantities. Service denominators and flow allocation must remain visible when a cautious policy avoids trading. |
| Niang, *Quality-Adjusted Hit-Ratio Targeting in Corporate Bond Market Making*, project-pinned [arXiv:2605.30643v1](https://arxiv.org/html/2605.30643v1), 2026 | Sections 3–6 connect residual markouts, quality weights and the scalar dual. Sections 11–12 discuss calibration requirements and misclassification if public credit effects are omitted. | The residual-cost signal already has an estimation interpretation. Study uncertainty in that signal rather than claim that recognising estimated toxicity is new. Use the project's [pinned source audit](source-audit.md) for the implemented equation labels. |

The search used combinations of `robust market making model uncertainty`, `market making partial information general intensities`, `estimated adverse selection Bayesian market making` and `quality adjusted hit ratio uncertainty`. Publisher, author-repository and arXiv records were preferred over rewritten summaries. A September 2026 Hawkes/adversarial preprint, [arXiv:2609.22785](https://arxiv.org/abs/2609.22785), also surfaced, but its primary text could not be retrieved in this check and was not used to support a technical claim. Forward/backward citation tracing and a complete assessment of newer work remain a proposal gate.

## Smallest information model

Retain one bond, two named flows, known logistic fill curves, known request intensities, zero drift and a hard inventory limit. Quotes depend on time and inventory, as in the existing controls, rather than cash balances. Unknown nonnegative costs $c_f^\star$, for $f\in\{L,H\}$, are constant during one deployment horizon. They are charged once per filled unit in actual cash. They are not price jumps or extra weighted cash charges.

Before deployment, observe independent synthetic residual-cost measurements

$$Y_{f,j}=c_f^\star+\varepsilon_{f,j},\qquad \varepsilon_{f,j}\sim N(0,\tau^2).$$

Here $\tau$ is declared known observation noise, not price volatility. These exogenous observations isolate cost-estimation error from quote-dependent sampling. They are not a validated model of real client markouts. A real study would first remove observable credit/factor effects and address selection and missing observations.

Split pre-period measurements into construction data $D_{\mathrm{train}}$ and independent metric data $D_{\mathrm{metric}}$. Both policy families receive exactly the same two datasets. Form $\widehat c_f=\max(0,\overline Y_f)$ from the construction data. A simultaneous nominal 95% confidence box is

$$\mathcal C(D_{\mathrm{train}})=\prod_f[\ell_f,u_f],\quad
\ell_f=\max(0,\overline Y_f-z\tau/\sqrt{n_f}),\quad
u_f=\max(0,\overline Y_f+z\tau/\sqrt{n_f}),$$

where $z=\Phi^{-1}(1-0.05/4)$ uses a Bonferroni allocation for two two-sided intervals. For radius multiplier $\rho$, replace $z$ by $\rho z$; $\rho=1$ is the nominal confidence model and $\rho=0$ is a plug-in control. Coverage depends on the stated unbiased independent Gaussian observation model. It is not asserted under biased observations or distribution shift.

Freeze a shared, observable reference metric before choosing construction targets:

$$\widetilde w_f=\exp(-s\widehat c_f^{\mathrm{metric}}),\qquad
\widetilde h_Q(\pi)=\frac1T\mathbb E\int_0^T
\frac{\sum_i a_i\widetilde w_{f(i)}I_i(q_t)f_i(\delta_i^\pi(t,q_t))}
{\sum_i a_i\widetilde w_{f(i)}}dt.$$

The original denominator includes inventory-blocked requests. Calibrate every compared target to the same $\widetilde h_Q$ using known fill dynamics and the existing forward evaluator, sampled overlap and no extrapolation. No generating cost is needed for this service calculation: in this restricted model a fixed policy's inventory transition law does not depend on the cash cost charged after a fill.

True generating costs and $\exp(-s c_f^\star)$ remain hidden from construction, target search and policy selection. They are used only for final economic accounting and a separately labelled true-quality diagnostic. Matching the precommitted estimated metric does **not** establish matching under unknown true-quality weights. Report that diagnostic mismatch; never retune on it or re-label it as matched service.

## A bounded robust policy-selection problem

Start with existing raw and quality target families at strength 20. For each family $F$, construct candidates with model costs $d\in\{\widehat c,u\}$, using unit construction weights for raw and $\exp(-sd_f)$ for quality. Calibrate each candidate's preferred target to the same desired reference service $h_0$. Keep all other market/risk inputs common. Record the construction denominator and retain the existing normalization caveat.

Let $\Pi_F(h_0)$ contain only successfully calibrated candidates. Select

$$\pi_F^{\mathrm{rob}}\in\arg\max_{\pi\in\Pi_F(h_0)}
\min_{c\in\mathcal C}J_c(\pi),\qquad
J_c(\pi)=\mathbb E_c[\mathrm{net\ marked\ PnL}]
-\frac{\gamma_I\sigma^2}{2}\mathbb E_c\int_0^Tq_t^2dt.$$

This is finite-family static selection. Nature chooses one cost vector for the whole horizon. It is not a solved robust HJB, and no minimax interchange or reuse of the nominal scalar-dual uniqueness theorem is assumed.

There is an immediate sanity result, derived for this proposal: for a fixed candidate, expected filled volumes $V_f(\pi)$ are nonnegative and independent of charged costs, so

$$J_c(\pi)=J_0(\pi)-\sum_f c_fV_f(\pi),\qquad
\min_{c\in\mathcal C}J_c(\pi)=J_u(\pi).$$

Thus this simplest box-uncertainty objective reduces to upper-cost evaluation. An upper-confidence-cost policy is an essential baseline, not an optional competitor. If all observed effects are explained by this reduction, record that result and do not sell candidate selection as a new robust-control method. A later dynamic problem would need an explicit uncertainty process, observation filtration and timing/rectangularity assumptions before deriving an HJB.

## Baselines and feasibility experiment

| Policy | Information and purpose |
| --- | --- |
| Cost-aware risk-only | Same estimated costs; an unmatched service reference |
| Plug-in raw and plug-in quality | Same construction data and shared reference metric; isolates the existing target-weighting comparison |
| Upper-confidence-cost raw and quality | Same confidence box; tests whether simple pessimistic cost inputs explain the effect |
| Selected raw and selected quality | Each family receives the same candidate budget and max-min selection rule |
| Oracle-cost quality | Diagnostic only, excluded from selection and any deployable-benefit claim |

Begin with inventory cap 5, unit RFQs, one-day horizon, equal flow probabilities, the existing size-1 logistic curve, volatility 1 and risk aversion 0.03. Use one requested attained reference service, 15%, sensitivity 3 and zero terminal charge. Declare small-case numerical settings and refine them before comparing effects. Infeasible matches remain reported exclusions.

The main matrix has actual costs $c_L^\star=0.2$ and $c_H^\star\in\{0.2,0.4,1.0\}$, construction sample sizes $n_f\in\{32,128\}$, and interval-radius multipliers $\rho\in\{0,1\}$, giving twelve cells. Fix $\tau=0.4$ and 128 independent metric observations per flow. Two separately labelled stress cells add high-flow observation bias $-0.4$ or $+0.4$ at the large-gap, $n_f=32$, $\rho=1$ setting. Those stresses deliberately violate the confidence model.

Use independent outer draws of the two pre-period datasets. First use 16 outer draws as a variance pilot, then choose and freeze the final outer count between 64 and 256 to project a 95% paired half-width of at most 0.1 currency for net and risk-adjusted PnL differences. Final outer seeds exclude the pilot. Exact forward economics per draw make the estimation dataset, not each RFQ, the sampling unit. If realised replay is added later, pair policies on shared tapes and use outer-dataset means for intervals; paths sharing an estimate must not be counted as independent estimation experiments.

Save estimates, confidence bounds, empirical coverage, metric weights, selected candidates, target searches, exclusions, numerical checks and all outcomes. Report net PnL, PnL minus inventory risk, raw and per-flow service, reference service error, true-quality diagnostic mismatch, exposure and costs. Prespecify that all neutral/adverse cells and unmet precision targets remain visible. Only after this pilot is informative should the existing 1/5/20 request ladder and cap 20 be added.

## Decision gates and possible negative results

1. **Mathematical gate:** verify zero-radius reduction to plug-in costs, the upper-corner identity, unit-weight reduction to raw targeting, cash-cost reconciliation and numerical refinement. Exact policy identity uses a separate identical-estimates/unit-weights control. Equal true costs with independent noisy estimates need not yield equal constructed weights; that case measures spurious discrimination rather than enforcing identity. Any failed mathematical identity blocks economic interpretation.
2. **Information gate:** audit that generating costs, test markouts and final outcomes never enter metric fitting, target calibration or selection. Report confidence coverage under both nominal and biased data.
3. **Economic gate:** estimate paired improvements against both plug-in and upper-confidence baselines. Call a benefit supported only when its prespecified primary 95% interval excludes zero, its magnitude exceeds numerical error, and attained reference service matches. Treat across-cell intervals as marginal, not simultaneous discoveries.
4. **Research gate:** continue toward a larger extension only if the question survives the literature check and the pilot reveals a reproducible structural limitation, uncertainty/service tradeoff or counterexample. A universal positive PnL result is not required. Failure to beat simple upper-cost inputs is a useful limitation, not evidence of novelty.

If static cost uncertainty is exhausted by the upper-corner reduction, the narrower fallback is to characterise how uncertainty in the **quality metric itself** changes service guarantees and flow allocation. An online filtering/control extension is another possibility, but it would add a belief state and endogenous observation problem already related to Campi and Zabaljauregui. Joint acquisition/quoting or large portfolios remain outside this first proposal.

No robust policies, observation experiments or MTP-2 numerical findings have been implemented or reported by this document. Its deliverable is a falsifiable proposal and a bounded feasibility design for supervisor review.
