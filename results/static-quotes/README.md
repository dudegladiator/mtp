# Static quote exports

Regenerate from the repository root:

```bash
uv run --locked python -m mtp.cli.export_quotes
```

The example has zero inventory risk, residual costs, transaction costs, and service penalties. Parameters are $\alpha=2$, $\beta=2$ inverse-price units, and reference price 100. All prices use generic price units per asset unit. This is an independently specified static example.

| Result | Value |
| --- | --- |
| Optimal offset | 0.5237392455124328 |
| Fill probability at optimum | 0.04532645914133468 |
| Expected spread revenue per requested unit | 0.023739245512432738 |
| Dealer bid | 99.47626075448757 |
| Dealer ask | 100.52373924551243 |

`pricing-curves.csv` evaluates 301 offsets from zero to three times the optimum. `pricing-curves.png` plots those values and marks the optimum. `quote-summary.json` records configuration, outputs, and runtime package versions. There is no random sampling in this calculation. Repeated exports are byte-identical in the tested environment. Rendering can differ across operating systems and font installations.

![Fill probability and expected revenue](pricing-curves.png)

See the [derivation](../../docs/static-quoting.md) and [source audit](../../docs/source-audit.md). Published numerical-figure reproduction starts in later milestones.
