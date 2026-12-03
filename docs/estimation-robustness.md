# Estimation robustness frontier

## Question

The matched-service study shows that quality targeting can improve expected economics when the policy receives useful flow-cost information. Its underestimation and overestimation cases are isolated points. This additional synthetic experiment asks how the result changes across a declared grid of supplied high-flow costs while the true costs remain fixed.

This is our robustness analysis. It is not a source-paper reproduction, an empirical calibration, an online learning model, or a new robust controller.

## Experiment contract

The actual market, request process, inventory constraints, risk settings and reference quality weights remain fixed. The true low/high flow costs are read from `configs/frontier-scenario.json`. Only the high-flow cost supplied to policy construction changes.

At each supplied estimate:

1. Construct raw and quality-target policy families using the same estimated-cost market.
2. Score both families under one reference quality metric formed from the fixed actual costs.
3. Match each family to the declared attained expected quality service using the first adjacent sampled crossing and bracketed bisection.
4. Exclude estimates outside the overlapping sampled service range. Do not extrapolate.
5. Compare deterministic forward net PnL, PnL minus inventory risk, actual flow costs, inventory exposure, raw service and flow-level service.

The sweep does not attach Monte Carlo confidence intervals to these deterministic forward differences.

## Break-even definition

A **break-even estimation bracket** is either:

- an evaluated estimate where quality-minus-raw forward economic value is exactly zero, or
- two adjacent evaluated estimates whose economic differences have opposite signs.

The export may linearly interpolate within a sign-change bracket to place a descriptive marker on the figure. That marker is not an exact solved threshold, a confidence bound, or evidence of statistical significance. Multiple crossings are retained. If no crossing occurs on the sampled grid, the result says so rather than extrapolating.

## Configuration and outputs

The declared study is `configs/estimation-robustness-study.json`. It uses the baseline matched-service service level and strength, fixes the true high-flow cost at the scenario value, and sweeps supplied high-flow costs from 0 to 2 currency per filled asset unit.

Run from the repository root:

```bash
uv run --locked python -m mtp.cli.compare_estimation_robustness
```

The command writes the separate [saved result pack](../results/estimation-robustness/README.md), containing effective inputs, a JSON summary, a flattened CSV sweep, the main figure and separate timings. The configured run completed for all six estimates, and the saved-data test reconciles the CSV sweep, matching errors and break-even records.

## Interpretation

The x-axis is estimation error, supplied high-flow cost minus true high-flow cost. Positive quality-minus-raw economic value indicates that quality targeting has higher expected PnL minus inventory risk at the matched reference-quality service. The high-flow service panel explains whether the economic change is associated with reallocating service toward or away from expensive flow.

The experiment measures sensitivity to a fixed supplied estimate. It does not model how the estimate was learned, whether it is biased, or how it changes during trading. Those questions remain part of the proposed MTP-2 direction.
