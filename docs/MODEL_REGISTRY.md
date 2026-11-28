# Model registry

No trained or evaluated model has been verified. Vision service reports detector names in health metadata only; this is not evidence of inference. Record dataset, version, configuration, artifact location, schemas, metrics and limitations when validated.

Forecast baseline code: seasonal naive, moving average and TSB are implemented as pure functions; unit tests pass. No dataset evaluation, trained artifact or inference integration yet. These methods do not statistically correct stockout-censored demand.

LightGBM synthetic observed-sales model, seed 42, version 4.7.0, 200 pre-holdout-selected store-product series, 180 days, train/validation/test chronological. Features and metrics: ml/experiments/forecast_synthetic_200.json; local artifact: ml/artifacts/forecasting/lightgbm.joblib (ignored, trusted local files only). Inputs: 28 daily observed sales, last date, product category; outputs: recursive daily forecasts. Limitations: synthetic data, unknown stockouts, limited selected series, one-day evaluation only; no live API integration or real-world validation.

Recursive forecasting experiment used a separate earlier-cutoff evaluation-only LightGBM fit; the original saved model remains unchanged. See ml/experiments/forecast_recursive_horizons.json. Pricing response model not trained: all 975 store-product series have a single observed selling price, so a within-series response is not identifiable.

YOLOv8 nano ONNX generic detector, AGPL-3.0, source https://huggingface.co/unileon-robotics/YOLO8-ONNX, checkpoint SHA-256 FA2C856B0EFFEDCE4F49FFFD121F438247A64C8F633BF0E6D5E5960E869CCC5A, local artifact D:\dev-cache\models\yolov8n.onnx, OpenCV CPU. Single licensed shelf image smoke test yielded one broad class-72 detection; no mAP or SKU accuracy measured. No training performed. EasyOCR and CLIP adapters have no installed weights or verified inference. Use is subject to upstream model and dependency licences.

CLIP ViT-B/32 ONNX image encoder, MIT listed upstream: https://huggingface.co/khasinski/clip-ViT-B-32-onnx ; local D:\dev-cache\models\clip-visual-vit-b32.onnx; SHA-256 78E896B2C7301D01EDA84E280D7C7297299AA6F8BACC0F5F8FE5BD60D42D8AAE. 512-dimensional normalized image vectors on CPU; same-image reference smoke test only. No verified accuracy, real SKU index, domain training or PostgreSQL integration. Tesseract OCR attempted on one licensed can photo, output unreliable.

Speech candidate: Systran/faster-whisper-small (multilingual converted Whisper-small, upstream MIT listed, https://huggingface.co/Systran/faster-whisper-small). Optional CPU int8 Faster-Whisper 1.2.1 with integrated Silero VAD; configured local directory must include model.bin, config.json and tokenizer.json. Weights not downloaded, checksum/version and actual inference/evaluation pending. No language accuracy claims.

Stage 6: existing YOLO and CLIP ONNX adapters wired to live feature extraction; reference compatibility uses actual ONNX SHA-256 (64 hex characters). Existing dinov2-small/default/placeholder references deliberately excluded. Model loading and inference still need local execution and independent evaluation.

Stage 7 adds store-scoped CLIP reference registration with existing model SHA-256, provenance and deduplication; no new model weights or accuracy claims. Reviewed correction queue needs independent label validation and consent before training.

Stage 8 candidate: sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2, 384-dimensional normalized sentence vectors, local CPU, explicit artifact fingerprint. Model download, actual language coverage assessment (especially Kannada/Telugu), revision/license verification and retrieval evaluation pending. No model training claims.

Stage 9: OSRM deterministic OSM road-duration/distance baseline with OR-Tools mandatory pickup routing and workload penalty; no learned ETA model trained. Record OSM extract date, profile and OSRM version during local deployment. No real delivery labels available yet.

Stage 10 optional local Ollama instruction model (operator-selected checkpoint; small multilingual model candidate), structured JSON rewrite only. No checkpoint selected/downloaded or inference executed. Record exact license, model ID and evaluation before use. Deterministic grammar fallback is default.

Stage 11 reuses existing TSB and rule-constrained pricing services. Expiry and discrepancy detection are deterministic rules; no new trained model. Six-hour review cadence and 7-day expiry window are initial demo thresholds, not calibrated performance claims.

Stage 12 uses deterministic median interpurchase-day baseline, minimum three distinct purchase dates and regularity filtering; no learned household model. Local Tesseract list mode uses explicitly installed eng/kan/hin/tel packs; no actual OCR inference or new weights tested.

Stage 13 introduces no new AI models. Portal analytics uses recorded sales and explicit synthetic labels.

Stage 14 research-only trained ridge regressors: one-day demand per unit, pooled log(1+sales) response and simulated ETA. Dependency-free full-batch optimization with train-only scaling and validation-selected L2 penalty; coefficients in stage14_synthetic_benchmark.json. No deployment or artifact promotion. Existing model registry and real evaluation requirements unchanged.

Stage 15 does not alter AI model artifacts or accuracy evidence.

Stage 17 part 7: selected sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2 revision e8f8c211226b894fcb81acc59f3b34ba3efd5f42 (Apache-2.0 per upstream model metadata, https://huggingface.co/sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2). CPU-only smoke workflow explicitly acquires safe weights; no hosted model or trained checkpoint. English/Hindi listed, Kannada/Telugu not explicitly listed; exploratory fixture queries only. Model execution and metrics pending.

Stage 17 part 8: model CI 46141911517 passed actual MiniLM CPU inference, pgvector indexing, hybrid retrieval, location/budget constraints, stale-vector exclusion and reindex. Model revision e8f8c211226b894fcb81acc59f3b34ba3efd5f42, fingerprint 543db7d820f60387ea9c449860be7ed9dd925dac0e67ae2f5df2c18139accce6. Eight synthetic fixture products and ten authored queries, index 5717.31 ms; lexical/semantic/hybrid recall@3 0.60/0.60/0.80; NDCG@3 0.763093 hybrid. Both code-mixed queries missed. Core CI 46141911493 also passed (114 backend, five frontend, four browser roles, offline synchronization, seeded worker). Added boundary-aware alias expansion for discovery and regression test; separate speech/vision CI for pinned multilingual Whisper tiny CPU and actual Tesseract English printed fixture. New runs pending; no claims of human speech, SKU detection, handwriting or real-world accuracy. No hosted changes.
Whisper candidate: Systran/faster-whisper-tiny revision d90ca5fe260221311c53c58e660288d3deb8d356, MIT upstream metadata https://huggingface.co/Systran/faster-whisper-tiny. Generated speech smoke only; no trained model, no human accuracy claim. Tesseract English printed fixture only.

Stage 17 part 9: actual speech and OCR workflow 46142170185 succeeded. Whisper tiny on five generated speech fixtures: WER 1.10, CER 0.75, intent exact 0.20, entity F1 0.285714, language accuracy 0.40; only English shopping intent correct, four others clarified. Mean auto inference latency 0.362s; not adequate for multilingual promotion. Tesseract printed fixture recognized BASMATI RICE 1 KG and two-item list; 240.11/136.65 ms, malformed input and absent detector handling passed. Improved semantic run 46142170086 on the same ten queries: lexical/semantic/hybrid recall@3 0.90/0.60/1.00, hybrid NDCG@3 1.00, both code-mixed fixtures retrieved. Reused fixture not unseen evaluation. Core run 46142170042: 115 backend tests, five frontend tests, all four browser roles/offline and proactive worker passed. Added live rolling-origin TSB/MA/seasonal selection on common disjoint chronological blocks with insufficient-evidence fallback, model selection diagnostics in API/merchant graph, and actual local OSRM container smoke on artificial OSM-format roads. New forecasting and routing tests await CI; no learned live model promotion, real road or human accuracy claim. Hosted unchanged.
