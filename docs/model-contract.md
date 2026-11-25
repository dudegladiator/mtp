# Common model contract

This contract fixes the conventions for the simulator and solvers. The implementation covers static quoting, RFQ generation, inventory-aware control, policy replay, and cash/inventory accounting. The paper-specific scenarios retain their published units, with explicit conversions before any common comparison.

## State, prices, and units

| Symbol | Meaning | Common experiment unit |
| --- | --- | --- |
| $t,T$ | Time and horizon | Days |
| $S_t^i$ | Reference price of asset $i$ | Currency per asset unit |
| $q_t^i$ | Dealer inventory, positive for a long position | Asset units |
| $z>0$ | Request size | Asset units |
| $X_t$ | Cash | Currency |
| $\delta^b,\delta^a$ | Dealer bid and ask offsets | Currency per asset unit |
| $\mu^i,\sigma^i$ | Arithmetic price drift and volatility | Currency per asset unit per day, and per square-root day |
| $\Sigma_{ij}=\rho_{ij}\sigma^i\sigma^j$ | Price covariance rate | Currency squared per asset-unit squared per day |
| $\lambda^{i,s,k,\tau}$ | Opportunity intensity for asset, side, size bucket, and flow type | Requests per day |
| $f^{i,s,k,\tau}(\delta)$ | Conditional fill probability per opportunity | Dimensionless |
| $\lambda f$ | Executed-request intensity | Fills per day |
| $c^{i,s,k,\tau}$ | Synthetic residual flow cost per executed unit | Currency per asset unit |
| $w^{i,s,k,\tau}$ | Quality weight | Dimensionless |

An asset unit can represent a bond or one unit of face notional. Declare the choice in each scenario. If one bond has face value $F$, its face notional is $Fz$, while its marked value is $S_tz$. A price expressed per 100 face requires division by 100 before multiplication by face notional. A basis point is $10^{-4}$ of the stated base. Yield-spread basis points require a duration or pricing conversion to obtain cash-price units.

The static quote example uses generic price units and a generic asset unit. Its default $\beta=2$ has inverse-price units. It has no empirical calibration or bond-duration assumption.

## Dealer sides and accounting

| Request | Dealer price | Filled inventory change | Filled cash change |
| --- | --- | --- | --- |
| Client sells, dealer bids | $P^b=S-\delta^b$ | $+z$ | $-z(S-\delta^b)$ |
| Client buys, dealer asks | $P^a=S+\delta^a$ | $-z$ | $+z(S+\delta^a)$ |
| Unfilled request | Quoted price | Zero | Zero |

For example, start with $X=3000,q=0,S=100$. A client sells 10 units at the dealer bid 99.9. The new state is $X=2001,q=10$, so marked wealth is $2001+10(100)=3001$. Starting from the original state instead, a client buying 10 units at ask 100.1 leaves $X=4001,q=-10$, again wealth 3001. Each example captures one currency unit before costs and subsequent price changes.

With a synthetic cost $c$ per filled unit, subtract $zc$ once from cash. Marked wealth is $X+q^\top S$. Economic PnL is the change in marked wealth after declared execution and terminal costs. A running inventory penalty belongs in the control objective and is reported separately from cash PnL.

For the inventory-risk control model, use

$$
\mathbb E\left[X_T+q_T^\top S_T-\ell(q_T)
-\frac{\gamma}{2}\int_0^T q_t^\top\Sigma q_t\,dt\right],
$$

where $\gamma$ has inverse-currency units and $\ell$ is a currency-valued terminal cost. The price process is $dS_t=\mu\,dt+C\,dW_t$, with $CC^\top=\Sigma$. Paper symbols and penalty normalizations must be mapped explicitly to this objective.

## Service and information

For eligible bucket indices $j$, define the raw expected instantaneous service by

$$
r(\delta)=\frac{\sum_j z_j\lambda_j f_j(\delta_j)}{\sum_j z_j\lambda_j}.
$$

Quality-weighted service inserts $w_j$ in both sums. The original opportunity denominator includes inventory-blocked requests, whose executed intensity is zero. A realized path ratio uses executed and requested volumes from that path. Mean path ratios, ratios of expected volumes, and time averages of instantaneous service must carry separate labels. Zero opportunity volume makes a realized ratio undefined.

The [implemented raw service target](hit-ratio-targeting.md) adds $\kappa W(r-r^*)^2/2$ as a running noncash objective cost. It penalizes instantaneous expected service, not the final realized ratio. Every policy in a comparison must be evaluated with the same risk and service objective, including a risk-only baseline.

A policy may observe the current price, time, inventory, request information, and configured flow-cost estimates. Future price increments and execution uniforms are unavailable at quote time. Synthetic generating costs and policy estimates will be recorded separately.

At inventory boundaries, suppress fills that would leave the declared domain. The simulator and numerical reference use the same rule. The RFQ event engine and its hand-worked tests enforce these accounting and information rules. The [simulation notes](rfq-simulation.md) specify execution, terminal marking, and PnL attribution. The [control notes](inventory-control.md) map the objective to the finite-state HJB and quote offsets.
