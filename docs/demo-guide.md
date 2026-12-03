# Research demonstration guide

The presentation combines small calculations from the shared models with the completed saved research studies. The live replay is an illustration; the research views contain the forward expectations, multi-path confidence intervals and numerical checks used for conclusions.

## Start locally

From the repository root:

```bash
uv sync --locked
uv run --locked streamlit run app.py --server.address 127.0.0.1 --server.port 8501 --browser.gatherUsageStats false
```

Open `http://localhost:8501`. Install the locked environment before disconnecting from the internet. The application reads local models, configurations and saved result packs; it does not fetch market data or run the full research batches. External source links are optional reading, not application dependencies.

## A 13-minute presentation route

These are speaking-time budgets, not a claim that a human rehearsal has already taken place. The technical walkthrough and observed execution checks are recorded separately in [demonstration verification](reviews/research-demonstration.md).

| Time | View and action | Explanation |
| --- | --- | --- |
| 0:00 to 1:00 | Overview | An RFQ asks the dealer for a price. Winning a trade earns spread revenue but changes inventory and may incur flow costs. State the question: which target gives better economics at the same attained quality service? |
| 1:00 to 2:00 | Overview, paper progression | Explain G2017 inventory control, BEGV approximation, BC2026 raw targeting and N2026 quality weighting. Distinguish source reconstructions from independently specified experiments. |
| 2:00 to 4:00 | Quote lab, change quote offset | Wider quotes increase margin per fill but lower execution probability. Show the analytic optimum and explain the units. This panel has no inventory continuation value. |
| 4:00 to 6:00 | RFQ replay, default parameters, Run | Use seed 2026. Step through requests and inspect side, quote, fill, cash, inventory and marked PnL. A dealer bid increases inventory. Costs are charged once per filled unit. |
| 6:00 to 7:30 | Replay, change policy, Play/Pause | Every policy sees the same request and random tape. Playback changes only the display cursor. Explain inventory-dependent quotes and inspect initial quote curves by size and flow. |
| 7:30 to 8:30 | Replay, change risk or preferred target, Run again | Input changes are pending until Run. Equal preferred targets do not give equal attained service. A single favorable path is not evidence of policy superiority. |
| 8:30 to 10:30 | Research evidence, matched-service baseline, strength 20 | Compare the saved 15% match. Quality targeting reduces costly fills and raw service while improving expected economics in this case. Show both net PnL and PnL minus inventory risk. |
| 10:30 to 11:30 | Research evidence, estimation robustness frontier | Show the sampled [1.2, 1.6] benefit-loss bracket and the descriptive 1.2868 crossing. Keep the neutral and adverse results visible, and state that this deterministic sweep is not a confidence interval or deployable learning procedure. |
| 11:30 to 13:00 | Report and MTP-2 proposal | Summarize numerical/statistical accuracy and remaining source assumptions. Propose estimated-cost, non-oracle calibration experiments without claiming that robust market making is new. |

The route can be shortened by showing one source benchmark and one matched point, or expanded during questions using the complete research catalogue.

## Keep the service definitions separate

| Displayed quantity | Meaning |
| --- | --- |
| Preferred service target | A parameter used to construct quotes |
| Replay raw or quality hit ratio | Filled/requested volume on that one realized path, with its original denominator |
| Replay time-average probability service | The service-rate integral along that realized inventory path; it is not an unconditional forward expectation |
| Saved forward expected quality service | The common attained metric used to calibrate research matches |
| PnL minus inventory risk | Net marked PnL less the declared running inventory-risk cost; it is not a Sharpe ratio |

Undefined realized ratios remain missing when their denominator is zero. An inventory-blocked request remains in the service denominator. Scientific conclusions come from the saved forward/multi-path evidence, not the playback speed or chosen demo seed.

## Offline fallback

If the application cannot start, open the [report draft](research-report.md) and the local images below. They require no server.

1. [Static quote tradeoff](../results/static-quotes/pricing-curves.png).
2. [Illustrative replay of the default demonstration](images/demo-replay.png).
3. [Inventory-control comparison](../results/inventory-control/simulation.png).
4. [Matched-service curves](../results/service-frontiers/frontiers.png).
5. [Matched economics and flow allocation](../results/service-frontiers/matched-outcomes.png).
6. [Robustness with marginal intervals](../results/service-frontiers/robustness.png).
7. [Matching and numerical accuracy](../results/service-frontiers/accuracy.png).
8. [Estimation robustness and costly-flow allocation](../results/estimation-robustness/estimation-robustness.png).

The result packs retain their configurations, seeds, CSV data, summaries and interpretation notes. The app offers their data and figures for download. Keep the repository and installed environment on the presentation laptop; external paper links are not needed for the fallback.

## Regenerate the illustrative fallback

This exports one path from the same backend used by the app. It does not regenerate the research batches.

```bash
uv run --locked python - <<'PY'
from pathlib import Path
from matplotlib.figure import Figure
from matplotlib.backends.backend_agg import FigureCanvasAgg
from mtp.demo import run_demo

run = run_demo(Path("configs/demo.json"), seed=2026)
figure = Figure(figsize=(11, 6))
FigureCanvasAgg(figure)
inventory, profit = figure.subplots(2, 1, sharex=True)
for name, rows in run["ledgers"].items():
    times = [r["time"] for r in rows]
    label = name.replace("_", " ")
    inventory.step(times, [r["inventory"] for r in rows], where="post", label=label)
    profit.plot(times, [r["pnl"] for r in rows], label=label)
inventory.set_ylabel("Inventory (asset units)")
profit.set(xlabel="Time (day)", ylabel="Net marked PnL (currency)")
for axis in (inventory, profit):
    axis.grid(alpha=0.25)
    axis.legend()
figure.suptitle("Illustrative shared-tape RFQ replay, seed 2026; preferred targets are not service matches")
figure.tight_layout()
Path("docs/images").mkdir(exist_ok=True)
figure.savefig("docs/images/demo-replay.png", dpi=150)
PY
```

## Before presenting

- Start from the default configuration and confirm that Run records the applied seed and parameters.
- Check one fill in the ledger against cash, inventory, cost and PnL.
- Check that Next, Previous, Reset and Play/Pause only change the playback position.
- Inspect the matched baseline and the estimation frontier's positive, near-zero and adverse regions.
- Open the static fallback and report without an internet connection.
- Perform and time the spoken presentation on the actual laptop. Technical navigation timings do not establish a speaker's delivery time.
