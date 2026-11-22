# MTP

Inventory-aware RFQ market making with service and flow-quality targets.

The project studies how a bond dealer balances spread revenue, inventory risk, and client service. MTP-1 follows a sequence of published models and research preprints, implements their relevant methods, and evaluates their assumptions through controlled synthetic experiments.

## Project documents

- [12-week plan](docs/12-week-plan.md) defines the weekly deliverables and review criteria.
- [Simulation and demonstration design](docs/simulation-and-demo.md) specifies the model, experiments, Streamlit presentation, and verification approach.
- [Research papers](papers/README.md) contains the reading order, version-pinned PDFs, and reproduction targets.
- [Progress](docs/progress.md) records the accepted work and the next review.

## Working scope

The core experiment uses one bond, two flow types, and a small request-size ladder. A two-bond benchmark connects the implementation to the multi-asset approximation literature. Mathematical derivations, numerical solvers, reproducible simulations, and an interactive presentation develop together.

Python, NumPy, SciPy, and pandas will support computation. Matplotlib will produce report figures. Streamlit and Plotly will support interactive demonstrations. pytest will cover mathematical and accounting checks. Dependencies and executable commands will be introduced in the Week 1 PR.

## Review workflow

This planning PR establishes the scope and paper collection. Each implementation week gets its own branch and pull request based on the latest accepted work. Harsh reviews and merges each PR before the next implementation week begins. A week is a reviewed milestone; dates will follow the actual review schedule.

Each weekly PR includes the completed deliverables, exact verification commands, results and deviations, presentation evidence, and outstanding questions. The progress document is updated in that PR. Research findings receive their source attribution when presented.

## Current status

The planning documents and four core PDFs are available for review. Weekly implementation is pending plan approval. Numerical reproduction and empirical validation are pending.
