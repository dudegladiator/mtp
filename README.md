# MTP

Inventory-aware RFQ market making with service and flow-quality targets.

The project studies how a bond dealer balances spread revenue, inventory risk, and client service. MTP-1 follows a sequence of published models and research preprints, implements their relevant methods, and evaluates their assumptions through controlled synthetic experiments.

## Project documents

- [Implementation roadmap](docs/implementation-roadmap.md) defines the capabilities and verification needed for the complete MTP system.
- [Simulation and demonstration design](docs/simulation-and-demo.md) specifies the model, experiments, Streamlit presentation, and verification approach.
- [Model contract](docs/model-contract.md) fixes notation, units, dealer sides, and accounting.
- [Static quote mathematics](docs/static-quoting.md) derives and verifies the static quote optimum.
- [RFQ simulation](docs/rfq-simulation.md) explains the event engine, accounting, baseline policies, and reproducible run commands.
- [Inventory control](docs/inventory-control.md) derives the finite-inventory HJB, quote extraction, and time-refinement checks.
- [Quadratic approximation](docs/quadratic-approximation.md) derives and evaluates the single-bond BEGV policy.
- [Two-bond benchmark](docs/two-bond-benchmark.md) explains covariance-aware control, matrix approximation, and BEGV graphical comparisons.
- [Raw hit-ratio targeting](docs/hit-ratio-targeting.md) derives and evaluates the BC2026 service-target mechanism.
- [Raw-target studies](docs/raw-target-studies.md) document the conditional BC2026 reconstruction and controlled heterogeneous-flow comparison.
- [Quality-adjusted targeting](docs/quality-targeting.md) derives the N2026 weighted dual and equally informed policy comparison.
- [Matched service frontiers](docs/service-frontiers.md) calibrate attained quality service and separate economic outcomes, numerical error, and paired uncertainty.
- [Estimation robustness frontier](docs/estimation-robustness.md) sweeps supplied flow-cost estimates and records sampled break-even brackets.
- [Demonstration guide](docs/demo-guide.md) gives the local app command, presentation route and offline fallback.
- [Research report draft](docs/research-report.md) brings together the methods, source comparisons, results and limitations.
- [MTP-2 proposal](docs/mtp2-proposal.md) defines a bounded estimated-cost extension and its relationship to existing literature.
- [Demonstration verification](docs/reviews/research-demonstration.md) records backend, UI, scientific and integration checks.
- [Baseline validation](docs/baseline-validation.md) explains the forward law, Monte Carlo uncertainty, and G2017 graphical reconstruction.
- [Source audit](docs/source-audit.md) maps reproduction targets to published inputs and unresolved details.
- [Foundations verification](docs/reviews/foundations.md) records tests and acceptance evidence.
- [Simulation verification](docs/reviews/rfq-simulation.md) records the test-first implementation and replay checks.
- [Baseline verification](docs/reviews/baseline-validation.md) records independent probability, statistical, and paper-marker checks.
- [Control verification](docs/reviews/inventory-control.md) records analytic, numerical, boundary, and integration checks.
- [Research papers](papers/README.md) contains the reading order, version-pinned PDFs, and reproduction targets.
- [Progress](docs/progress.md) records the accepted work and the next review.

## Working scope

The system runs the selected paper models, simulates RFQ trading, compares policies under matched conditions, and supports a demonstration for the professor. The core experiment uses one bond, two flow types, and a small request-size ladder. A two-bond benchmark connects the implementation to the multi-asset approximation literature. The Streamlit app uses these shared models and preserved research results.

The implementation uses Python, NumPy, SciPy, Matplotlib, pandas, Streamlit, pytest, and Ruff. The dependency versions and artifact hashes are pinned in `uv.lock`.

Quote mathematics, control solvers, and validation calculations live under `src/mtp/`. Request generation, accounting, quote policies, and replay have separate modules under `src/mtp/`. Command-line entry points live in `src/mtp/cli/`, and tests follow the responsibilities they verify.

## Run the research demonstration

From the repository root, with Python 3.12 or later and [uv](https://docs.astral.sh/uv/getting-started/installation/):

```bash
uv sync --locked
uv run --locked streamlit run app.py --server.address 127.0.0.1 --server.port 8501 --browser.gatherUsageStats false
```

Open `http://localhost:8501`. Explore the quote tradeoff, run a small shared-tape replay, or inspect all thirteen saved research studies and download their evidence. Input changes apply to the replay when Run is pressed. Its equal preferred targets do not match attained service; the saved matched-service study supports those economic comparisons. See the [guide](docs/demo-guide.md) for a speaking route, service definitions and local fallback figures. Install the locked dependencies before presenting offline.

## Run the RFQ simulation

Install Python 3.12 or later and [uv](https://docs.astral.sh/uv/getting-started/installation/), then run from the repository root:

```bash
uv sync --locked
uv run --locked python -m mtp.cli.simulate
```

This runs both baseline policies on the same seeded opportunities and exports [their ledgers, summary, and plot](results/single-bond/README.md). The supplied configuration declares its generic units and synthetic parameters. To change the seed:

```bash
uv run --locked python -m mtp.cli.simulate --seed 42 --output-dir /tmp/mtp-rfq-example
```

## Baseline validation

```bash
uv run --locked python -m mtp.cli.validate_baseline
```

This exports [the 512-path study, confidence intervals, probability laws, and G2017 marker comparison](results/baseline-validation/README.md). The paper benchmark retains its original units and records the terminal-cost assumption.

## Quadratic approximation study

```bash
uv run --locked python -m mtp.cli.compare_approximation
```

This compares the quadratic policy with a refined numerical reference in four declared regimes and exports [errors, objectives, paired simulations, and timings](results/approximation-comparison/README.md). Both use zero terminal cost and the same execution limits. Timing measurements are kept separate from deterministic research outputs.

## Two-bond benchmark

```bash
uv run --locked python -m mtp.cli.compare_two_asset
uv run --locked python -m mtp.cli.compare_two_asset --config configs/begv-two-bond.json --output-dir results/begv-two-bond
```

The first command exports [the synthetic correlation study](results/two-bond-comparison/README.md). The second preserves BEGV Section 6's units and grid and exports [selected published quote-marker comparisons](results/begv-two-bond/README.md), reference refinement, and quote/value surfaces. Timings are recorded separately.

## Raw hit-ratio targeting

```bash
uv run --locked python -m mtp.cli.compare_hit_ratio
```

This exports [the common-objective service-target comparison](results/hit-ratio-comparison/README.md): numerical risk-only control, numerical target control, and quadratic target control on shared event tapes. The saved scenario is explicitly synthetic; preferred targets, expected service, realized hit ratios, cash PnL, and running penalties are reported separately.

## Source reconstruction and flow-cost study

```bash
uv run --locked python -m mtp.cli.reconstruct_raw_target
uv run --locked python -m mtp.cli.compare_flow_costs
```

The first exports [conditional BC2026 graphical comparisons](results/bc-reconstruction/README.md), horizon/time diagnostics, and volatility sensitivity. Missing published inputs remain explicit assumptions. The second exports [two-flow cost/information comparisons](results/flow-cost-comparison/README.md), original-denominator flow service, and paired replay intervals. It compares equally informed risk-only and raw-target controls with a cost-unaware raw policy under identical actual execution costs. Attained-service frontiers remain a separate study.

## Quality-adjusted targeting

```bash
uv run --locked python -m mtp.cli.compare_quality
```

This exports [the declared two-flow quality study](results/quality-comparison/README.md). All policies receive identical cost information and are scored under one common quality criterion per case. Results report both raw and quality service, actual costs, cash PnL, inventory risk, flow allocation, and paired intervals. Unit weights and zero strength provide reduction controls.

## Matched attained-service study

```bash
uv run --locked python -m mtp.cli.compare_frontiers
```

This exports [matched raw/quality policy comparisons](results/service-frontiers/README.md), target-family curves, flow allocation, compact robustness cases, and numerical checks. Matching uses one fixed reference quality metric per comparison. Disjoint pilot seeds choose a fixed final replay budget; paired final confidence intervals exclude the pilot. Economic comparisons use PnL and PnL minus inventory risk, without construction service penalties. These are synthetic curves over the declared policy families.

## Estimation robustness frontier

```bash
uv run --locked python -m mtp.cli.compare_estimation_robustness
```

This exports [the additional estimation-sensitivity study](results/estimation-robustness/README.md). Actual costs and attained reference-quality service remain fixed while the high-flow cost supplied to policy construction is swept. The saved grid brackets the loss of the forward economic advantage between supplied costs 1.2 and 1.6; linear interpolation gives a descriptive crossing at 1.2868, not an exact or statistically significant threshold.

## Verification and static quote example

To solve inventory control and compare all three policies on a shared tape:

```bash
uv run --locked python -m mtp.cli.solve_inventory
```

This exports [value tables, quote curves, refinement results, and replay ledgers](results/inventory-control/README.md). Its synthetic configuration isolates inventory risk with zero flow costs. The HJB module is independent of replay, and both command-line workflows share scenario loading and reporting.

```bash
uv run --locked pytest -q
uv run --locked ruff check src tests app.py
uv run --locked ruff format --check src tests app.py
uv run --locked python -m mtp.cli.export_quotes
```

The final command exports a quote summary, CSV data, and [pricing curves](results/static-quotes/README.md). For the exact hand-worked example:

```bash
uv run --locked python -m mtp.cli.export_quotes --alpha -2 --beta 1 --reference-price 100 --output-dir /tmp/mtp-hand-example
```

## Review workflow

Use focused pull requests for coherent functionality and research changes. Harsh reviews and merges them. The roadmap orders the work by dependencies and capability.

Each PR includes the changed behavior, exact verification commands, observed results, and material limitations. Scientific results include their source attribution, configuration, and reproduction status. Maintain the documentation and saved experiments needed to regenerate and explain the final results.

## Current status

The implementation includes the model contract, four-paper source audit, static quote optimizer, RFQ event engine, inventory-aware HJB reference, replay policies, reconciled ledgers, and reproducible exports. Forward-law and Monte Carlo validation and a G2017 graphical reconstruction are available. The single-bond quadratic study and two-bond covariance benchmark include selected BEGV graphical comparisons. Raw hit-ratio targeting and common-objective policy comparisons are implemented on a declared synthetic scenario. A conditional BC2026 reconstruction agrees with 28 selected graphical observations under declared missing-input assumptions. A controlled heterogeneous-flow experiment separates policy cost information from actual accounting. Quality-adjusted numerical control and equally informed comparisons are available in a declared two-flow scenario. Matched attained-service comparisons and compact robustness experiments are complete with paired uncertainty, numerical checks and a reproducible result pack. The additional estimation-robustness frontier identifies a sampled benefit-loss bracket while retaining its deterministic and synthetic limitations. The integrated demonstration, report draft, offline fallback and scoped MTP-2 proposal are available. Final slides and a timed spoken rehearsal remain. Empirical validation would require suitable data.
