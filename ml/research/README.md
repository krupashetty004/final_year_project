# Stage 14 synthetic research benchmark

Run Node.js 22+ from the repository root:
    node ml/research/stage14_benchmark.mjs --output D:/dev-cache/stage14-run
Optional --export-data writes the synthetic JSONL tables. The target directory must not already exist. No network, paid APIs or hosted database writes. Preserve original SQLite seed; the new data is a separate research scenario, not an import into production. Generated data and weights should stay outside Git. Report includes fitted coefficients, training means/scales, regularization and sample counts. Fixed seed 42; days 0–139 training, 140–174 validation, 175–209 held out. Validation selects ridge penalty; test never selects it. Compare units separately. Actual experiment function executed in the connector's JavaScript runtime; Node CLI wrapper and file export not executed here.

Forecast: one-day prediction of simulated latent demand using prior observed uncensored history and known current candidate price, calendar and seasonal signal. Train/validation exclude censored observations. Restricts evaluation to history with valid lag7 and at least one prior uncensored day. No claim on real demand, 7/14/30-day performance or production model selection. Original recursive LightGBM/TSB experiment remains separate.

Pricing: randomized within-series simulated prices allow a pooled regression of log(1+sales). The price feature coefficient is not a causal real elasticity or a recommendation; excluding censored observations may bias it. No profit/waste improvements claimed. Existing constraint-based pricing and approval rules remain unchanged.

ETA: ridge regression on simulated road proxy, stops, congestion flag and load; compare fixed-speed baselines. No OSRM inference, GPS data or real arrival observations. Basket: exhaustive enumeration compares budget-feasible synthetic choices with cheapest-per-line greedy, independent of actual OR-Tools integration. These are scenario results only.

For all agents, retain independent evaluation evidence: vision SKU top-k/mAP/unknowns on disjoint capture sessions; speech WER/CER and intent/entity F1 by language on disjoint speakers; semantic NDCG on human-labelled queries; agent recovery/latency on live transaction fixtures. No fake labels or scores. Use collection templates in ml/datasets/collection_templates.md. External datasets and real samples remain pending; only existing synthetic generator and this generated benchmark are selected for this execution.

Stage 17 controlled comparisons: from services/api run python -m app.verify_research_comparisons --output D:/dev-cache/controlled-research.json after installing API requirements. Actual graph/solver run against deliberately scripted stock responses; fusion uses authored similarity/label cases. One-shot retains safety gates but disables refresh. Results measure behavior on these scenarios only. CI uploads machine-readable results; no scores claimed until execution.
