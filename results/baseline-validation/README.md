# Baseline validation results

```bash
uv run --locked python -m mtp.cli.validate_baseline
```

The synthetic logistic study uses seeds 2026 through 2537, 512 independent paths, and common tapes across three policies. The scenario and units match the saved inventory-control experiment. The source-unit G2017 reconstruction is a separate benchmark in the same pack. See [the mathematics and interpretation](../../docs/baseline-validation.md).

| Metric | Fixed spread | Static quote | Inventory control |
| --- | --- | --- | --- |
| Forward expected net PnL | 27.487013 | 34.144120 | 33.184784 |
| Monte Carlo mean PnL | 28.571414 | 34.992545 | 33.655677 |
| 95% PnL mean interval | [26.718552, 30.424276] | [32.696420, 37.288670] | [31.397701, 35.913654] |
| Forward expected exposure | 280.344032 | 200.674431 | 87.125385 |
| Monte Carlo mean exposure | 271.636615 | 203.142664 | 87.944788 |
| Forward expected penalized payoff | 13.469811 | 24.110398 | 28.828514 |
| Monte Carlo mean penalized payoff | 14.989583 | 24.835412 | 29.258438 |
| Forward expected filled volume | 55.330189 | 38.053415 | 34.698301 |

Control has lower expected raw PnL and lower exposure than static quotes, and a higher expected penalized payoff. These are properties of the declared synthetic model. All forward expectations for PnL, objective, exposure, and filled volume lie inside their respective reported 95% mean intervals. The intervals are marginal and approximate, with no simultaneous coverage guarantee.

| Paired control minus static | Mean difference | 95% mean interval |
| --- | --- | --- |
| Net PnL | -1.336868 | [-2.738871, 0.065135] |
| Penalized payoff | 4.423026 | [2.935655, 5.910397] |
| Inventory exposure | -115.197875 | [-131.499673, -98.896077] |

The PnL-difference interval includes zero. Pairing uses differences on each shared seed. Exposure is integrated squared inventory, in asset units squared times days, and is not cash. Probability mass error is below $5\times10^{-16}$ and minimum probability is zero in the saved runs. Forward refinement changes are reported separately for each metric in its own units.

The G2017 calculation uses the published parameters in original units and a declared zero terminal cost. All 16 Model B circle markers from Figures 8 and 9 match within the declared graphical tolerance. Maximum marker error is $1.68\times10^{-10}$ dollars per dollar face, versus a conservative $4.5\times10^{-6}$ extraction tolerance. Tightened integration changes quotes by at most $5.6\times10^{-13}$. An alternative terminal cost of $1/k$ changes initial quotes by at most $9.1\times10^{-9}$. This is a graphical reconstruction with a documented missing-source-input assumption.

| File | Contents |
| --- | --- |
| `config.json`, `control.json` | Synthetic scenario and HJB settings |
| `gueant-config.json` | Source-unit parameters and declared terminal cost |
| `summary.json` | Seeds, versions, source hash, forward expectations, refinement, Monte Carlo and paired intervals, marker provenance, and benchmark sensitivities |
| `samples.csv` | Every seed/policy's accounting, risk, fills, volumes, and terminal inventory |
| `forward.npz` | Time and inventory grids plus each policy's full probability law |
| `gueant-quotes.csv` | Each published graphical marker, computed quote, signed error, and tolerance |
| `validation.png` | Forward expectations against simulation mean intervals |
| `gueant-model-b.png` | Published graphical markers overlaid with the numerical benchmark |

![Forward expectations and Monte Carlo intervals](validation.png)

![G2017 Model B graphical reconstruction](gueant-model-b.png)
