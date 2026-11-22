from mtp.events import EventTape, Flow, MarketConfig, SizeBucket
from mtp.policies import FixedSpread
from mtp.reporting import comparison_figure
from mtp.simulation import DealerConfig, run_simulation


def test_comparison_plot_includes_all_three_policies():
    market = MarketConfig((SizeBucket(1, 0),), (Flow("standard", 1),))
    result = run_simulation(EventTape(market, 0, (), 100), FixedSpread(1), DealerConfig(2))
    figure = comparison_figure(
        {"fixed_spread": result, "static_quote": result, "inventory_control": result},
        {
            "scenario": "test",
            "seed": 0,
            "units": dict.fromkeys(("time", "quantity", "cash", "price"), "unit"),
        },
    )
    assert figure.axes[3].get_legend_handles_labels()[1] == [
        "fixed spread",
        "static quote",
        "inventory control",
    ]
