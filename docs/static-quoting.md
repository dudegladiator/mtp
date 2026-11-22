# Static logistic quoting

## Question and assumptions

How far from the reference price should a dealer quote when the only trade-off is spread revenue versus execution probability?

Consider one side, one request size, and one flow bucket. Inventory risk, residual flow costs, transaction costs, and service penalties are zero. The reference price is fixed during the decision. The logistic fill probability is

$$
f(\delta)=\frac{1}{1+\exp(\alpha+\beta\delta)},\qquad
\alpha\in\mathbb R,\quad\beta>0.
$$

Here $\alpha$ is dimensionless and $\beta$ has inverse-price units. Signed offsets are allowed. Positive offsets place a dealer bid below reference or an ask above reference. These conventions match the [model contract](model-contract.md).

Expected spread revenue per requested asset unit is

$$
J(\delta)=\delta f(\delta).
$$

For size $z>0$ and opportunity rate $\lambda>0$, expected revenue per unit time is $\lambda zJ(\delta)$. Multiplication by this positive constant preserves the optimizer. Separate sides have the same optimum when their fill parameters agree.

## Derivation and uniqueness

The fill derivative and objective derivative are

$$
f'(\delta)=-\beta f(\delta)(1-f(\delta)),\qquad
J'(\delta)=f(\delta)\left[1-\beta\delta(1-f(\delta))\right].
$$

Thus a stationary point satisfies $\beta\delta(1-f(\delta))=1$. Set $y=\beta\delta-1$. Rearrangement gives

$$
y e^y=e^{-\alpha-1},\qquad
\boxed{\delta^*=\frac{1+W_0(e^{-\alpha-1})}{\beta}}.
$$

The Lambert $W_0$ function solves $we^w=x$ on the principal real branch. Its argument here is positive, so $y>0$ and $\delta^*>0$.

For $\delta>0$, the function $h(\delta)=\beta\delta(1-f(\delta))$ is strictly increasing, starts at zero, and tends to infinity. Therefore $J'$ changes sign exactly once, from positive to negative. Negative offsets have negative revenue, $J(0)=0$, and $J(\delta)$ tends to zero as $\delta$ tends to positive infinity. The displayed stationary point is the unique global maximum over all real offsets.

## Implementation and independent checks

`LogisticQuoteModel` evaluates the fill curve using SciPy's `expit`. The optimizer uses `wrightomega(-alpha - 1)`, which equals $W_0(e^{-\alpha-1})$ for real inputs and avoids forming the potentially overflowing exponential. The Wright omega relation is $w+\log w=x$. See the official [expit](https://docs.scipy.org/doc/scipy/reference/generated/scipy.special.expit.html) and [wrightomega](https://docs.scipy.org/doc/scipy/reference/generated/scipy.special.wrightomega.html) documentation.

The independent reference minimizes the negative objective written directly with Python's exponential function. It shares no closed-form optimizer with the implementation. Twelve combinations of $\alpha\in\{-5,0,2,20\}$ and $\beta\in\{0.1,1,3\}$ compare dimensionless offsets $\beta\delta^*$ with relative tolerance $10^{-7}$. A separate first-order residual check uses absolute tolerance $10^{-10}$, including $\alpha=\pm1000$. At a saturated fill probability, this floating-point residual tests the numerical representation of the identity, so the moderate-parameter optimization checks supply additional evidence.

## Hand example

Choose $\alpha=-2,\beta=1,S=100$. Since $W_0(e)=1$, the optimum is $\delta^*=2$. The fill probability is $1/2$, and expected revenue is one price unit per requested unit. Symmetric dealer quotes are bid 98 and ask 102. At a size of 10 units, expected spread revenue per opportunity is 10 currency units on either side.

```bash
uv run --locked python -m mtp.cli.export_quotes --alpha -2 --beta 1 --reference-price 100 --output-dir /tmp/mtp-hand-example
```

The committed default export uses $\alpha=2,\beta=2,S=100$ in generic price units. It gives $\delta^*\approx0.5237392455$, fill probability $0.0453264591$, and expected revenue $0.0237392455$. This is our static example. Source-paper numerical figures remain future reproduction targets.

## Connection to the papers

The logistic Hamiltonian in N2026, Section 6, equations (25) to (28), admits a quote map with an inventory/cost argument $p$. The static implementation derives its $p=0$ special case directly. BC2026's riskless logistic pricing component is another connection. The [source audit](source-audit.md) records the broader objectives and reproduction inputs. Inventory-sensitive quotes require the later value-function calculation.
