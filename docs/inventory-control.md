# Single-bond inventory control

The reference implements the expected-wealth reduction in G2017, Section 2.2 Model B and equations (3.7) and (3.8), specialized to our marked RFQ arrivals and logistic fills. The logistic maximizer follows N2026, Section 6, equations (25) to (28). Both version-pinned sources are in [the paper collection](../papers/README.md).

This is an independently specified synthetic experiment. G2017's selected numerical figures use exponential execution intensities and different units. Reproducing those figures still requires the source-specific intensity model and terminal-cost decision recorded in [the audit](source-audit.md).

## Objective and reduction

Let $dS_t=\mu\,dt+\sigma\,dW_t$. A size-$z$ request arrives at rate $\lambda_z$ on each dealer side. Its flow label $\tau$ has probability $\pi_\tau$ and known execution cost $c_\tau$ per unit. Full fills change inventory by $+z$ on a bid and $-z$ on an ask. The objective is

$$
\sup_\delta\mathbb E\left[X_T+q_TS_T-\nu|q_T|
-\frac{\gamma\sigma^2}{2}\int_t^T q_s^2\,ds\right].
$$

Execution costs are already subtracted from cash. With $V(t,X,q,S)=X+qS+\theta(t,q)$, define

$$
p^b_{z,\tau}=c_\tau+\frac{\theta(t,q)-\theta(t,q+z)}{z},\qquad
p^a_{z,\tau}=c_\tau+\frac{\theta(t,q)-\theta(t,q-z)}{z}.
$$

For a fill curve $f_z(\delta)=1/(1+e^{\alpha_z+\beta_z\delta})$, our per-request, per-unit Hamiltonian is

$$
H_z(p)=\sup_{\delta\in\mathbb R} f_z(\delta)(\delta-p).
$$

We exclude arrival rate and request size from this definition. N2026's Hamiltonian includes its opportunity rate. Multiplying it a second time would be incorrect.

The first-order condition gives $1=\beta_z(\delta-p)(1-f_z(\delta))$. Write

$$
x=W_0(e^{-\alpha_z-\beta_zp-1}),\quad
\delta_z^*(p)=p+\frac{1+x}{\beta_z},\quad H_z(p)=\frac{x}{\beta_z}.
$$

The implementation evaluates $x$ as `wrightomega(-alpha - beta*p - 1)`, avoiding the intermediate exponential. Quotes are signed and unconstrained. A negative ask offset can encourage selling an unwanted long position.

With backward time $u=T-t$, the finite-state equation is

$$
\frac{d\theta}{du}(T-u,q)=\mu q-\frac{\gamma\sigma^2}{2}q^2
+\sum_{z,\tau}\lambda_z\pi_\tau z\left[
\mathbf1_{|q+z|\le Q}H_z(p^b_{z,\tau})+
\mathbf1_{|q-z|\le Q}H_z(p^a_{z,\tau})\right],
\qquad \theta(T,q)=-\nu|q|.
$$

There is no price grid: the linear wealth ansatz removes the reference-price state. The Brownian variance remains in the inventory penalty; drift contributes $\mu q$.

## Numerical contract

- Inventories lie on the exact declared lattice $-Q,-Q+h,\ldots,Q$. The cap, request sizes, and initial inventory must align with $h$. Decimal lattice checks use rational representations, consistent with replay accounting.
- An inadmissible jump contributes no term. The solver does not clip or reflect it. Replay blocks the same request before calling the policy.
- Explicit Euler integrates from the terminal condition. Since $-H'_z(p)=f_z(\delta^*)\in[0,1]$, `dt * market.total_rate <= 1` bounds the sum of controlled outgoing transition probabilities and ensures a monotone step. This is a conservative stability condition, not an accuracy guarantee.
- Returned times increase from zero to $T$. Quotes interpolate the value correction in time, then take the inventory difference. There is no inventory interpolation.
- The solution copies its tables into immutable buffers. Policies receive only current request/state information. A horizon or fill-model mismatch is rejected.
- `SimulationResult.summary(gamma)` reports net PnL, integrated squared inventory, inventory risk cost, and `objective = pnl - inventory_risk_cost`. Terminal and flow costs enter PnL once. Risk cost does not change cash.

The CLI derives the control cap and terminal cost from the same dealer configuration used for replay. Library callers must likewise match the solver's market, horizon, cap, and terminal cost to the simulator.

At expiry, zero flow and terminal costs recover the static optimizer for admissible jumps. Before expiry, even $\gamma=0$ can produce different quotes because finite inventory capacity has opportunity value. With no arrivals, the exact solution is $\theta(t,q)=-\nu|q|+(T-t)(\mu q-\gamma\sigma^2q^2/2)$.

## Run and inspect

```bash
uv run --locked python -m mtp.cli.solve_inventory
uv run --locked python -m mtp.cli.solve_inventory --seed 42 --output-dir /tmp/mtp-inventory-example
```

[The scenario](../configs/inventory-control-scenario.json) uses generic currency and asset units, a one-day horizon, sizes 1/5/20, rates 50/20/5 per day per side, volatility 1, cap 40, and terminal cost 0.01 per remaining unit. Both flow types have zero cost to isolate inventory control. [The control settings](../configs/inventory-control.json) declare $\gamma=0.1$, lattice step 1, and 600 time steps. Cost support is tested separately. No service target or flow-quality benefit is asserted here.

The command solves at 600, 1200, and 2400 time steps, reports aligned table changes and initial quote changes, and replays the 600-step policy alongside fixed and static quotes on the same tape. The [saved results](../results/inventory-control/README.md) include all three ledgers, the complete value table, sampled quote curves, and plots.

```python
import numpy as np

with np.load("results/inventory-control/values.npz", allow_pickle=False) as data:
    times = data["times"]
    inventories = data["inventories"]
    values = data["values"]  # shape: time points, inventory points
```

Time-step refinement tests numerical accuracy on the fixed lattice. Adding finer lattice points with the same jumps can introduce disconnected inventory classes. Increasing the hard cap changes available actions and is model sensitivity. Neither change should be presented as ordinary spatial convergence of a diffusion PDE.

The HJB correction at the initial inventory predicts the optimal expected future penalized gain under the declared model. One realized replay does not estimate that expectation reliably. Forward-law and multi-seed comparisons are the next validation step.
