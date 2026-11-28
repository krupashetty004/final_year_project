# Final local demonstration — Windows

The authoritative live app is React/Vite → FastAPI → PostgreSQL/Supabase. The original Express/SQLite preview remains separate and is not the demo backend. Verified application CI 46163604257: 420 backend tests, eight frontend tests, four Chromium portals, migration head 0018; native Windows fail-closed smoke 46163004687 passed. Expanded localization frontend job 141043835378 passed nine tests. The current feature branch adds migration 0019 and role approval; local tests pass, but disposable PostgreSQL migration testing and the live approval browser journey remain pending. The hosted database is still at 0018 with existing data; do not apply 0019 before isolated validation and explicit approval.

## 1. Pull without losing existing local files

From D:\final_year_project:
    git status
    git fetch origin
    git switch development/complete-agentic-platform
    git pull --ff-only

Stop if local changes or divergent history require reconciliation. Existing ignored services/api/.env and D: caches are preserved. For a fresh clone use the same branch. Prerequisites: Node 22+, Bun, Python 3.12 (Windows py launcher), Git, internet for dependency installation. Use PowerShell. Scripts do not bypass execution policy or install system packages. All explicit cache paths use D:; system installers/OS may still use C:.

    .\scripts\windows\retail.ps1 -Action Setup
    .\scripts\windows\retail.ps1 -Action Check

If existing Python venv is elsewhere, pass -ApiVenv with its full path each time. Keep existing private services/api/.env; if missing, copy services/api/env.local.example to services/api/.env and configure DATABASE_URL and unique JWT_SECRET locally. Obtain the actual Supabase connection string from dashboard Connect, use a direct or session-pooler connection and TLS; percent-encode password characters. Do not share credentials in chat or commit them. No Supabase browser/service key needed.

## 2. Database

The hosted project was previously verified at `0018_partial_damage`; the current working tree expects `0019_role_signup_approval`. The hosted target now has existing data and must not be seeded or migrated as part of this task. Validate 0019 on a disposable PostgreSQL database first; do not bypass the deploy guard or upgrade the hosted target without explicit operator approval. Check output identifies target and counts without printing credentials.

After isolated migration validation, use a dedicated disposable/local database for signup and browser testing. Do not follow the older hosted upgrade/seed procedure against the existing target. For a separately approved and backed-up target, the canonical upgrade command is:
    .\scripts\windows\retail.ps1 -Action Upgrade

Explicit confirmation is required. Hosted upgrade only accepts the reviewed project, TLS, base revision and empty core tables; unexpected targets or counts stop. Never stamp or manually recreate tables. Only after the target is confirmed empty and migration is validated:
    .\scripts\windows\retail.ps1 -Action Seed -Rebase

This dry-runs the actual SQLite snapshot first, then asks for import confirmation and four different private passwords. Rebase is optional for synthetic date freshness; it does not alter original SQLite. Import refuses nonempty tables and checks exact counts/stock conservation. Do not rerun if already seeded. Demo role logins:
- demo-customer@example.invalid
- demo-owner@example.invalid
- demo-delivery_partner@example.invalid
- demo-admin@example.invalid

Use the passwords entered locally. Do not use public/shared credentials. If the database is already migrated, Check and Seed separately; never reset it.

Role signup behavior on a validated test database:
- Customers become active after signup and can sign in immediately.
- Merchant, delivery-agent and administrator applications remain inactive until an existing active administrator approves them. Pending/rejected applicants cannot sign in; rejected applicants may reapply.
- Use an already active admin account to review applications. A new administrator applicant cannot approve itself. Existing seeded demo accounts remain separate and active.

## 3. Start services in separate PowerShell terminals at repository root

    .\scripts\windows\retail.ps1 -Action Api
    .\scripts\windows\retail.ps1 -Action Web

Open http://127.0.0.1:5173 (live portal). Use separate browser profiles or private windows for four roles. API docs http://127.0.0.1:8000/docs are local development only. In another terminal:
    .\scripts\windows\retail.ps1 -Action Health

Optional scheduled monitoring:
    .\scripts\windows\retail.ps1 -Action Worker
Stop with Ctrl+C. Do not start the separate expiry worker simultaneously.

## 4. Optional local models (explicit installs only)

The basic text/cart/COD workflow needs no paid model API. Missing optional models must show fallback/unavailable, not fake inference.

Vision: use existing verified D: YOLOv8 ONNX and CLIP ONNX weights and Tesseract executable. Install minimal ONNX dependencies with -Action VisionSetup. Set the following in the vision terminal, using actual existing paths:
    $env:VISION_YOLO_WEIGHTS='D:\dev-cache\models\yolov8n.onnx'
    $env:VISION_CLIP_ONNX='D:\dev-cache\models\clip-visual-vit-b32.onnx'
    $env:VISION_TESSERACT='D:\path\to\tesseract.exe'
    .\scripts\windows\retail.ps1 -Action Vision
Install eng/kan/hin/tel Tesseract language packs explicitly. See MULTIMODAL_VISION.md and VISION_REVIEW.md for reference images. Generic detector is not trained SKU detection. Vision worker is loopback only.

Speech: install services/api/requirements-speech.txt into the API venv; manually obtain the licensed multilingual faster-whisper model on D: and set SPEECH_MODEL_DIR. See RURAL_LANGUAGE.md.
Semantic: install requirements-semantic.txt into API venv; set TEXT_EMBEDDING_MODEL_DIR, run python -m app.modules.shopping.index_catalogue --apply from services/api. See SEMANTIC_SHOPPING.md.
Ollama: choose and install a trusted local model, store weights on D:, set OLLAMA_BASE_URL and OLLAMA_MODEL. See AGENT_ORCHESTRATION.md.
OSRM: use a local region graph and OSRM_BASE_URL=http://127.0.0.1:5000. See ROAD_DISPATCH.md. No public routing server by default. Straight-line fallback is labelled. Record actual model versions, licences and hashes; no auto downloads.

## 5. Demonstration sequence

1. Merchant: choose the seeded verified store and inspect inventory, sales analytics and forecast/reorder analysis. Record a physical receipt only with explicit quantity/cost/batch. Generate pricing proposal and review constraints before approving.
2. Customer: enter store-near coordinates displayed by the seed dry run (use synthetic address), choose exact sellable SKU from catalogue, quantity, budget and strategy. Generate basket, show five agent traces, approve current revision. Confirm delivery quote and COD separately.
3. Merchant: open store fulfillment and mark order prepared.
4. Rider: enter nearby coordinates, available profile and capacity. Admin: dispatch with verified parcel weight. Rider: accept, confirm each pickup, report exact confirmed COD amount and arrival. Customer: confirm receipt. Inspect order history, stock reduction and sale row.
5. Demonstrate failure recovery on separate order: stale proposal, explicit fresh review, repeated approval; do not deliberately create inconsistent physical stock. Show offline drafts while open, reconnect and verify server confirmation or blocked conflict. Do not use actual payment or real customer details.
6. Optional: local speech/vision/semantic/OSRM and proactive alerts. If a model is absent, demonstrate fallback honestly. Show synthetic benchmark report and independent validation limitations.

## 6. Verification and remaining gaps

After Api and Web start, run:

    .\scripts\windows\retail.ps1 -Action Accept
    .\scripts\windows\retail.ps1 -Action Validate

Accept is read-only runtime checks; Validate runs frontend and non-disposable backend tests. Never run disposable DB integration against hosted. CI verifies four roles, batching, partial/full COD refunds and exact damaged quantity write-offs. No actual cash transfers or guaranteed delivery times. See FINAL_HANDOVER.md for current evidence and remaining field/Windows limitations. Older historical checkpoint notes remain in IMPLEMENTATION_STATE.md and PROGRESS.md.
