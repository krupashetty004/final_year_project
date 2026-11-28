# Implementation state

Date: 2026-11-28. Branch: development/complete-agentic-platform. Baseline commit: 9c925b7.

Phase 0 audit started; foundation repair started. The original project-understanding.pdf was not present in the checkout; project specification is preserved in PROJECT_SPEC.md. README describes a React PWA, Express/SQLite preview, FastAPI foundation, PostgreSQL schema, synthetic generator and vision/ML scaffolds. The vision health endpoint lists model names but no inference endpoint was found. FastAPI exposes inventory, forecasting and pricing routers; there is no complete commerce or agent orchestration demonstrated. A generated SQLite database is tracked; do not delete user data without a migration decision. Dataset counts have not been verified.

Migration repair: initial Alembic migration now searches ancestor database paths, supporting repository and Docker mounts. Removed PostgreSQL automatic schema initialization to avoid applying schema twice; existing initialized volumes require inspection before migration and must not be destroyed. PostgreSQL migration has not been run.

Checks: npm test failed because dotenv is not installed; npm run lint failed because tsc is not installed; npm run build failed because vite is not installed. No dependency installation was attempted. Backend pytest failed during collection because sqlalchemy is not installed. Database integration, dataset counts and all six objectives remain unverified. No trained model or measured result has been established.

Next: inspect remaining routers, authentication, SQL and seeder, install dependencies with caches and environments on D:, run tests and migrations against a disposable PostgreSQL database, fix discovered defects, and complete the objective traceability matrix. Project is not production-ready. Do not infer that unauthenticated APIs or preview runtime are secure.


## 2026-11-28 continuation

Enhanced specification replaced the prior brief in PROJECT_SPEC.md. Installed frontend dependencies with bun --frozen-lockfile; npm test passed 5 tests, npm run lint passed, and npm run build passed with a bundle-size warning. These tests exercise the Express preview, not FastAPI parity. Backend venv and pip cache are on D:; installation was started and its completion must be checked. Docker and psql were not found in PATH; Docker configuration and PostgreSQL migrations remain unverified. No database volume was modified.

Read-only inspection of tracked synthetic SQLite: 20 stores, 800 products, 80 users (20 owners, 50 customers, 10 delivery partners), 44,160 sales. These are synthetic, not real-world observations. Added seasonal-naive, moving-average and TSB forecast functions with 4 passing unit tests; no training or evaluation performed, no API integration, and stockout censoring still needs proper modelling. No learned model has been trained. All core objectives remain incomplete.

Next: complete pip installation and backend tests; obtain a disposable PostgreSQL environment with pgvector and PostGIS, verify migrations, audit authentication and transaction safety, then integrate tested forecasting with authorized backend data. All project caches and artifacts must remain on D: wherever configurable.

## Forecasting checkpoint

Backend dependency installation completed; pip check passed and backend suite passed 6 tests before new changes. Forecast-specific tests passed 7 tests after the changes. The CPU synthetic experiment trained LightGBM 4.7.0 on 200 store-product series, selected using only training-period activity. It uses chronological 28-day validation and test windows, lagged features and one-day-ahead rolling evaluation. On held-out synthetic data, MAE is 1.2338 kg versus 1.9115 kg for 7-day moving average, and 1.0369 pieces versus 1.6543 pieces. See ml/experiments/forecast_synthetic_200.json for actual metrics and data hash. Mixed-unit aggregates are diagnostics only. No claim of real-world performance or multi-day forecast accuracy is made.

The model is at ignored ml/artifacts/forecasting/lightgbm.joblib. A 30-day recursive smoke prediction and replenishment calculation ran; this is not a multi-day evaluation or an authenticated API. Zero sales are not reliable evidence of zero demand: no historical stockout labels were available. MASE uses a training-only naive scale. PostgreSQL and Docker executables/services were not found in the checked locations. See docs/LOCAL_POSTGRES.md for prerequisites and a D: setup option. PostgreSQL migrations and all other agents remain unverified/incomplete. Next: implement rolling multi-horizon evaluation, proper stockout treatment and authorized integration; continue independent pricing, language, vision and delivery work.

## Recursive forecasts and pricing checkpoint

Ran isolated rolling-origin 7/14/30-day recursive evaluation on 200 synthetic series. Existing model artifact was not overwritten: an earlier-cutoff evaluation-only model was necessary because its original validation period left fewer than 30 subsequent days. Separate kg/pieces cumulative forecast errors are in ml/experiments/forecast_recursive_horizons.json. TSB outperformed LightGBM at 30 days in both units. The test origins overlap and unknown stockouts limit interpretation. Added validated forecast and replenishment input contracts; no authenticated API is connected.

Added deterministic pricing proposal engine and approval request/decision contracts. On the synthetic snapshot 743 of 975 items produced approval-required proposals, with zero detected violations of MRP, markup and daily movement among proposals; results are in ml/experiments/pricing_snapshot.json. This is a feasibility audit, not an estimate of profitability or waste reduction. No store-product series in the 975 had historical selling price changes, so learned price response cannot be identified from this data. No approval persistence, price mutation, exceptional below-margin clearance, or causal model is implemented. Four focused pricing/leakage tests passed. Continue with real authorization and transaction integration, inference/evaluation for vision, and other agent modules. PostgreSQL setup instructions were expanded; installation and migrations remain unverified.
