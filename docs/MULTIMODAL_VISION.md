# Stage 6: live multimodal inventory recognition

Reuse the existing local YOLOv8 ONNX and CLIP ViT-B/32 ONNX artifacts; no paid API. From services/vision activate its existing virtual environment. Install requirements if needed (minimal ONNX runtime: fastapi, uvicorn, numpy, pillow, opencv-python-headless, onnxruntime, python-multipart). Set VISION_YOLO_WEIGHTS, VISION_CLIP_ONNX and VISION_TESSERACT to existing local paths on D:. Start:

    uvicorn main:app --host 127.0.0.1 --port 8001

Do not expose this internal worker to the public internet. Run FastAPI and live Vite portal as previously documented. API uses VISION_SERVICE_URL (default http://localhost:8001). Only owners/admins of the chosen store can scan. Upload JPEG/PNG/WebP up to 8 MiB; worker decodes safely, runs existing detector, extracts up to eight crops, OCR, barcodes and fingerprinted CLIP vectors. Bounded worker and API slots prevent concurrent local inference; proxy and production worker isolation/timeouts remain required.

Live PostgreSQL catalogue matching considers exact barcodes, Unicode alias tokens and pgvector cosine similarity. Only store-owned or global reference vectors with matching SHA-256 model fingerprint and 512 dimensions qualify. Exact vector search is bounded by store catalogue; top 30 visual candidates and top five fused candidates. Stage 7 will add authorized reference registration and persistence. Until genuine compatible references exist, visual retrieval returns no candidates and barcode/OCR are available; no fake vectors or placeholders. Threshold and margin are conservative uncalibrated heuristics. Missing models or ambiguous matches are explicitly reported.

The live portal displays normalized boxes, OCR, barcode and evidence scores. No automatic inventory count, sale or stock adjustment. Generic detector can miss products; use smaller shelf photographs or manual stock controls. Stage 7 adds reviewed detections, correction queue and reference management. Do not claim completed recognition evaluation until independent photos and actual model runs exist.

Tests: from services/api run python -m pytest tests/test_live_vision.py; from services/vision run python -m pytest tests/test_pipeline.py. Test real shelf and independently photographed labeled SKU reference data separately. Hosted database untouched; no runtime tests executed in connector session.

## Bounded research comparison (not deployed)

Run `python verify_public_shelf.py --work-dir <new-directory>` from services/vision with the dependencies in `.github/workflows/public-shelf-pilot.yml`. Academic/noncommercial SKU-110K test-viewer subset, source and model hash verification; no automatic model promotion. Actual six-image results are in `ml/experiments/public_shelf_detection_pilot.json`. The stronger model is one-class localization, not SKU identity. Review all crops and independently verify inventory; live cap remains eight reviewed crops. No source image or checkpoint is checked into Git.
