# MTP

Inventory-aware RFQ market making with service and flow-quality targets.

The project studies how a bond dealer balances spread revenue, inventory risk, and client service. MTP-1 follows a sequence of published models and research preprints, implements their relevant methods, and evaluates their assumptions through controlled synthetic experiments.

## Project documents

- [12-week plan](docs/12-week-plan.md) defines the weekly deliverables and review criteria.
- [Simulation and demonstration design](docs/simulation-and-demo.md) specifies the model, experiments, Streamlit presentation, and verification approach.
- [Model contract](docs/model-contract.md) fixes notation, units, dealer sides, and accounting.
- [Week 1 mathematics](docs/week-01-mathematics.md) derives and verifies the static quote optimum.
- [Source audit](docs/source-audit.md) maps reproduction targets to published inputs and unresolved details.
- [Week 1 review](docs/week-01-review.md) records tests and acceptance evidence.
- [Research papers](papers/README.md) contains the reading order, version-pinned PDFs, and reproduction targets.
- [Progress](docs/progress.md) records the accepted work and the next review.

## Working scope

The core experiment uses one bond, two flow types, and a small request-size ladder. A two-bond benchmark connects the implementation to the multi-asset approximation literature. Weekly reviews use derivations, tests, tables, and exported plots. The final Streamlit presentation is integrated in Week 11 using the shared research code.

Week 1 uses Python, NumPy, SciPy, Matplotlib, pytest, and Ruff. The dependency versions and artifact hashes are pinned in `uv.lock`. Additional packages will be introduced when their implementation milestone needs them.

## Run Week 1

Install Python 3.12 or later and [uv](https://docs.astral.sh/uv/getting-started/installation/), then run from the repository root:

```bash
uv sync --locked
uv run --locked pytest -q
uv run --locked ruff check src tests
uv run --locked ruff format --check src tests
uv run --locked python -m mtp.week1
```

The final command exports a quote summary, CSV data, and [pricing curves](results/week-01/README.md). For the exact hand-worked example:

```bash
uv run --locked python -m mtp.week1 --alpha -2 --beta 1 --reference-price 100 --output-dir /tmp/mtp-hand-example
```

## Review workflow

The merged planning PR establishes the scope and paper collection. Each implementation week gets its own branch and pull request based on the latest accepted work. Harsh reviews and merges each PR before the next implementation week begins. A week is a reviewed milestone. Dates follow the actual review schedule.

Each weekly PR includes the completed deliverables, exact verification commands, results and deviations, presentation evidence, and outstanding questions. The progress document is updated in that PR. Research findings receive their source attribution when presented.

## Current status

Week 1 contains the model contract, four-paper source audit, static logistic quote optimizer, and reproducible exports. Its review evidence is recorded in the Week 1 notes. Published numerical-figure reproduction and empirical validation remain pending.
