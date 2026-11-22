# G2017 graphical reference data

`model-b-markers.csv` contains the 16 Model B circles in Figures 8 and 9, printed pages 35 and 36 of the collected `1605.01862v5` PDF. The source SHA-256 in `extraction.json` matches [the paper manifest](../../papers/manifest.json). The file records each marker's PDF coordinates, side, inventory in request-size lots, mapped offset, and uncertainty.

The PDF contains vector graphics. Circular markers consist of four cubic Bezier segments with a white fill and black stroke. Their bounding-box centers were extracted with PyMuPDF from the two plots, deduplicated by x coordinate, and visually checked against the captions. Figure 8 contains bid inventories -4 through 3; Figure 9 contains ask inventories -3 through 4. The excluded endpoints are the hard-boundary quotes.

Axes were calibrated using the plot borders and displayed endpoint ticks. For each row, reproduce its mapped value with

$$
\delta=-0.0002+0.0005\frac{y_{\mathrm{bottom}}-y_{\mathrm{center}}}{y_{\mathrm{bottom}}-y_{\mathrm{top}}}.
$$

The plot bounds and x mappings are in `extraction.json`. Coordinates are measured in PDF points from the top left. The uncertainty of $4.5\times10^{-6}$ dollars per dollar face is a conservative half-marker-height graphical tolerance. It is not uncertainty in the source parameters or terminal condition. The center coordinates retain precision for auditability; the source plot does not establish that many significant digits in the economic model.

These are graphical reference points, not author-supplied numerical tables. Attribute the source to Olivier Guéant, *Optimal market making*, [arXiv:1605.01862v5](https://arxiv.org/abs/1605.01862v5), Section 6. No source PDF bytes were changed.
