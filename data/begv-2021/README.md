# BEGV selected quote markers

`quote-markers.csv` contains 24 graphical observations from printed pages 31 and 32, Figures 8 to 11, in `papers/bergault-et-al-2022-closed-form-approximations-v5.pdf`. The source is BEGV2021, arXiv revision `1810.04383v5`.

The paper's legend identifies circles as size-12500 requests, black as numerical quotes, and gray as closed-form approximations. Twelve black circles and twelve gray circles are selected at inventory $q_1\in\{-37500,0,37500\}$ with $q_2=0$ or $q_2\in\{-150000,0,150000\}$ with $q_1=0$, according to the figure's varying coordinate. These are selected graphical observations, not author-supplied numerical data.

The 24 plotted observations represent 20 unique policy/inventory queries, because zero inventory appears in two figures for each bond. They are not independent statistical observations.

Each circle is an eight-Bezier vector path. Its center is the center of its bounding rectangle. Map its PDF x/y coordinate affinely using the actual tick-line positions and labelled tick values recorded in `extraction.json`. Only paths whose x coordinate matches the selected lattice inventory are retained; legend symbols lie outside those x positions. CSV rows retain the one-based PDF page, zero-based vector drawing index, and center coordinates, so each observation can be located in the original PDF without raster digitization. PyMuPDF was used for this one-time source inspection; it is not a runtime dependency.

The uncertainty is 1.5 PDF points converted through each vertical axis calibration. This conservatively covers marker half-height and graphical reading/calibration, not numerical-scheme error or missing model inputs. The extraction manifest pins PDF SHA-256, CSV SHA-256, and the source scenario's market/control settings. The comparison command rejects changed bytes or mismatched settings.

All source-marker comparisons use initial dealer bid offsets, euros per asset, and admissible inventory jumps. The two policies are compared separately with their corresponding published marker type. Agreement with these 24 points must not be described as reproducing every source figure or the source's Monte Carlo experiment.
