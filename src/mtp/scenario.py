"""Load and canonicalize a declared synthetic RFQ scenario."""

import json
from dataclasses import asdict
from pathlib import Path

from mtp.events import Flow, MarketConfig, SizeBucket
from mtp.quotes import LogisticQuoteModel
from mtp.simulation import DealerConfig


def load_scenario(path: Path, seed_override: int | None) -> tuple[dict, MarketConfig, DealerConfig]:
    config = json.loads(path.read_text(encoding="utf-8"))
    required = {"scenario", "seed", "units", "market", "dealer", "fixed_offset"}
    if set(config) != required:
        raise ValueError("configuration must contain exactly: " + ", ".join(sorted(required)))
    if not isinstance(config["scenario"], str) or not config["scenario"]:
        raise ValueError("scenario must be a nonempty name")
    if set(config["units"]) != {"time", "quantity", "price", "cash"} or not all(
        isinstance(value, str) and value for value in config["units"].values()
    ):
        raise ValueError("units must name time, quantity, price, and cash")
    if seed_override is not None:
        config["seed"] = seed_override
    if type(config["seed"]) is not int or config["seed"] < 0:
        raise ValueError("seed must be a nonnegative integer")
    parameters = dict(config["market"])
    parameters["sizes"] = tuple(
        SizeBucket(**{**bucket, "fill_model": LogisticQuoteModel(**bucket["fill_model"])})
        for bucket in parameters["sizes"]
    )
    parameters["flows"] = tuple(Flow(**flow) for flow in parameters["flows"])
    market = MarketConfig(**parameters)
    dealer = DealerConfig(**config["dealer"])
    config["market"], config["dealer"] = asdict(market), asdict(dealer)
    return config, market, dealer
