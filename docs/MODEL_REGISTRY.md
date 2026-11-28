# Model registry

No trained or evaluated model has been verified. Vision service reports detector names in health metadata only; this is not evidence of inference. Record dataset, version, configuration, artifact location, schemas, metrics and limitations when validated.

Forecast baseline code: seasonal naive, moving average and TSB are implemented as pure functions; unit tests pass. No dataset evaluation, trained artifact or inference integration yet. These methods do not statistically correct stockout-censored demand.

LightGBM synthetic observed-sales model, seed 42, version 4.7.0, 200 pre-holdout-selected store-product series, 180 days, train/validation/test chronological. Features and metrics: ml/experiments/forecast_synthetic_200.json; local artifact: ml/artifacts/forecasting/lightgbm.joblib (ignored, trusted local files only). Inputs: 28 daily observed sales, last date, product category; outputs: recursive daily forecasts. Limitations: synthetic data, unknown stockouts, limited selected series, one-day evaluation only; no live API integration or real-world validation.

Recursive forecasting experiment used a separate earlier-cutoff evaluation-only LightGBM fit; the original saved model remains unchanged. See ml/experiments/forecast_recursive_horizons.json. Pricing response model not trained: all 975 store-product series have a single observed selling price, so a within-series response is not identifiable.
