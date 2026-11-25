# BC2026 graphical reference

These are selected observations from Barzykin and Ciceri, *Bond Market Making with a Hit-Ratio Target*, arXiv 2604.20406v2. The [pinned PDF](../../papers/barzykin-ciceri-2026-hit-ratio-target-v2.pdf), its SHA-256, source URL, search audit, reconstruction assumptions, image hashes, and axis calibrations are recorded in [extraction.json](extraction.json). The [CSV](markers.csv) is checksum-pinned separately. These are graphical measurements, not author-supplied numerical ordinates.

The PDF embeds 800 by 500 PNGs. PDF pages 8, 9, and 10 correspond to printed pages 7, 8, and 9. Extract the image bytes with a PDF image extractor (the recorded xrefs are 453, 454, 456, and 459). The source bytes and calibration coordinates permit independent remeasurement without rerunning a fit.

| Figure | Selected metric | Observations |
| --- | --- | --- |
| 1 | Blue numerical ask-offset curve, size 1 | Inventory -49/-45/-40/40/45/49 |
| 2 | Blue numerical instantaneous-service curve | Same six inventories |
| 3 | Blue numerical applied dual | Same six inventories |
| 5 | Blue expected service and orange penalized objective | Strengths 0.1/1/10/100/1000, five observations each |

For Figures 1 to 3, choose the nearest calibrated x column, select pixels within 12 RGB levels per channel of (31,119,180), and use the middle of the single contiguous y crossing. Each chosen crossing spans fewer than five pixels. Inventory points exclude legends and avoid the clipped endpoint at 50. For Figure 5, calibrate log10 strength and each y axis separately. Use the blue RGB above and orange (255,127,14), exclude the recorded legend region, and try the adjacent left/right column if an endpoint contains no matching pixel. The CSV records the actual sampled pixel column and midpoint.

Y-axis values use the linear tick calibrations in the manifest; Figure 5 x values use logarithmic calibration. A conservative three-vertical-pixel uncertainty covers line width, antialiasing, and small calibration/column effects. It is a graphical tolerance, not a statistical confidence interval or a solver error bound. Markers were not used to fit volatility, grid, or other inputs. Figure 4 has a qualitative reconstruction only.

All 28 selected observations agree within those graphical tolerances in the [conditional reconstruction](../../results/bc-reconstruction/README.md). Missing source volatility, normalization, grid, and stationary-policy details remain unresolved. Agreement with a selected curve does not establish exact replication of the full paper.
