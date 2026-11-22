"""Export static logistic quotes, pricing curves, and run metadata."""

import argparse
import csv
import json
import math
import platform
from pathlib import Path

import matplotlib
import numpy as np
import scipy
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure

from mtp.quotes import LogisticQuoteModel


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--alpha", type=float, default=2.0)
    parser.add_argument("--beta", type=float, default=2.0)
    parser.add_argument("--reference-price", type=float, default=100.0)
    parser.add_argument("--output-dir", type=Path, default=Path("results/static-quotes"))
    args = parser.parse_args()

    try:
        model = LogisticQuoteModel(alpha=args.alpha, beta=args.beta)
        optimal = model.optimal_offset()
        if not math.isfinite(args.reference_price):
            raise ValueError("reference price must be finite")
        bid = args.reference_price - optimal
        ask = args.reference_price + optimal
        if not math.isfinite(bid) or not math.isfinite(ask):
            raise ValueError("quoted prices are outside the representable float range")
        plot_upper = 3 * optimal
        if not math.isfinite(plot_upper):
            raise ValueError("plot range is outside the representable float range")
    except ValueError as error:
        parser.error(str(error))

    offsets = np.linspace(0, plot_upper, 301)
    probabilities = model.fill_probability(offsets)
    revenues = model.expected_revenue(offsets)
    summary = {
        "scope": "Static logistic quoting with zero inventory and flow costs",
        "price_unit": "price units per unit asset",
        "alpha": model.alpha,
        "beta": model.beta,
        "reference_price": args.reference_price,
        "optimal_offset": optimal,
        "optimal_fill_probability": float(model.fill_probability(optimal)),
        "optimal_expected_revenue": float(model.expected_revenue(optimal)),
        "dealer_bid": bid,
        "dealer_ask": ask,
        "environment": {
            "python": platform.python_version(),
            "numpy": np.__version__,
            "scipy": scipy.__version__,
            "matplotlib": matplotlib.__version__,
        },
    }

    figure = Figure(figsize=(10, 4))
    FigureCanvasAgg(figure)
    for axis, values, label in zip(
        figure.subplots(1, 2),
        (probabilities, revenues),
        ("Fill probability", "Expected revenue per unit requested"),
    ):
        axis.plot(offsets, values)
        axis.axvline(optimal, color="tab:orange", linestyle="--", label="Optimal offset")
        axis.set_xlabel("Quote offset (price units)")
        axis.set_ylabel(label)
        axis.grid(alpha=0.25)
        axis.legend()
    figure.suptitle("Static RFQ quoting with zero inventory and flow costs")
    figure.tight_layout()

    args.output_dir.mkdir(parents=True, exist_ok=True)
    figure.savefig(args.output_dir / "pricing-curves.png", dpi=160)
    with (args.output_dir / "pricing-curves.csv").open("w", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["offset", "fill_probability", "expected_revenue"])
        writer.writerows(zip(offsets, probabilities, revenues))
    (args.output_dir / "quote-summary.json").write_text(
        json.dumps(summary, indent=2, allow_nan=False) + "\n", encoding="utf-8"
    )
    print(json.dumps(summary, indent=2))
    print(f"Results written to {args.output_dir}")


if __name__ == "__main__":
    main()
