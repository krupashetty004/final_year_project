# Final local demonstration — Windows

The authoritative live app is React/Vite → FastAPI → PostgreSQL/Supabase. The original Express/SQLite preview remains separate and is not the demo backend. Latest verified complete core CI: 238 backend tests, five frontend tests, four Chromium portals, seeded waste advisor and migration head 0014 passed in run 46148863608. Separate model fixture evidence is documented in EVALUATION.md. Windows runtime and hosted seed remain unverified.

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

Hosted project has now been upgraded and verified at 0014_order_budget; application data is still empty. Run Check first. For this hosted target skip Upgrade when head is confirmed. Stop API/worker and take an appropriate backup before upgrading. Check output identifies target and counts without printing credentials. Canonical upgrade is:
    .\scripts\windows\retail.ps1 -Action Upgrade

Explicit confirmation is required. Hosted upgrade only accepts the reviewed project, TLS, base revision and empty core tables; unexpected targets or counts stop. Never stamp or manually recreate tables. Once head is reached:
    .\scripts\windows\retail.ps1 -Action Seed -Rebase

This dry-runs the actual SQLite snapshot first, then asks for import confirmation and four different private passwords. Rebase is optional for synthetic date freshness; it does not alter original SQLite. Import refuses nonempty tables and checks exact counts/stock conservation. Do not rerun if already seeded. Demo role logins:
- demo-customer@example.invalid
- demo-owner@example.invalid
- demo-delivery_partner@example.invalid
- demo-admin@example.invalid

Use the passwords entered locally. Do not use public/shared credentials. If the database is already migrated, Check and Seed separately; never reset it.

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

    .\scripts\windows\retail.ps1 -Action Validate

This runs frontend checks and non-DB pytest; disposable database integrations are CI-only unless separately configured. No hosted test fixtures. Corrected Actions run 46140607124 passed actual import and exact upgrade. Hosted schema has been applied and verified; local seed and startup remain. Browser/device smoke, all optional models and road routing, real-world independent model evaluation, full translations, complete post-pickup incident recovery, multi-order batching and advanced extensions remain open. See PROGRESS.md and TASKS.md. Do not deploy the local demo publicly; production requires TLS, trusted proxy, least-privilege database role, independent security review, backups and operational monitoring. No production-readiness claim.

Hosted status: Actions run 46140607124 on 6ebfa9c: 107 backend tests passed in 6.28s (2 warnings), 5 frontend tests passed; corrected canonical 0003→0013 offline SQL, schema permission checks, actual tracked SQLite snapshot import, stock conservation, duplicate import rejection and four demo logins passed. Isolated import counts: users 81, stores 20, products 800, aliases 800, suppliers 20, inventory listings 975, batches 975, sales 44160, price history 975, competitor prices 855. On 2026-11-28 applied the exact CI-generated Alembic SQL body via Supabase migration transport `alembic_0003_to_0013_verified_ci_46140607124` with transaction guards for base revision, empty application tables and post-migration security. Direct hosted verification: head 0013_security_sessions, 46/46 application relations including alembic_version have RLS, zero table grants to anon/authenticated/service_role, zero users/stores/products/sales. Hosted seed not applied; user enters private passwords locally. Supabase transport records deployment history; Alembic remains authoritative schema revision. PostGIS extension advisories remain; no production readiness claim.

**Stage 17 part 6:** hosted migration 0014_order_budget is verified and applied. Run Check to confirm head, then Seed with private passwords, followed by Api and Web. Browser smoke for merchant, rider and admin remains pending.

Actions run 46141337439 on 0153e4c: frontend frozen install, TypeScript, build, five tests passed; isolated migration to 0014 and 114 backend tests passed (6.53s, two warnings), including final delivery budget enforcement and competitor pricing rule. Chromium installed; actual seeded import and four API logins passed; proactive worker checked five listings, zero failures/partials, unchanged stock/price/version snapshot; real customer browser role (mobile viewport, Kannada, catalogue, logout) passed. Merchant browser timed out locating the Your store dropdown; rider/admin browser and IndexedDB checks did not execute. Explicit translated accessible label, robust option readiness and independent role failure collection now committed, awaiting CI. Applied only the CI-verified canonical 0013→0014 SQL delta through Supabase migration transport with empty-target/revision/security guards on 2026-11-28. Direct hosted verification: 0014_order_budget, approved_budget_paise bigint exists, 46/46 application relations RLS, zero Data API role grants, zero users/orders. Hosted seed not applied. Existing extension advisories remain.

Stage 17 part 13: hosted migration head remains 0014; latest full application green run 46142961610 predates offline catalogue/expiry changes. Wait for corrected CI before final local demonstration. Hosted seed/private passwords and actual Windows runtime are still pending.

Current acceptance matrix: docs/ACCEPTANCE_MATRIX.md. Hosted head 0014, private seed and Windows startup pending. Earlier Docker run 46146611122 passed full order journey and private ports; latest revision rebuild remains separate.

Optional separate local Docker path: docs/DOCKER_DEMO.md. Earlier Compose CI passed; do not confuse Docker data with hosted Supabase.

Independent field evaluation: see ml/datasets/collection_templates.md; no field data or credentials should be committed.

Current operator acceptance: see FINAL_HANDOVER.md. After Api and Web start, run ` .\scripts\windows\retail.ps1 -Action Accept` from repository root. This is a credential-free read-only smoke, not a login or model check.

Current verified baseline: Core CI 46149262494 at b8628f8 passed 249 backend tests (8.14s, two warnings), five frontend tests/build, four browser roles, real seed, worker, waste on 16 listings, and all four credential-free loopback readiness checks. Docker 46149262391 at same commit passed full restricted-role container order journey, seed, Nginx proxy, migration replay, private bindings and Windows parser. Windows operator runtime remains unverified.
Optional admin dispatch duration limit is added; new integration pending. It bounds the estimate from dispatch, not promised arrival or live traffic.

Current migration gate: development targets 0015_delivery_batches (pending isolated CI); hosted remains 0014. Do not start the new API against hosted until 0015 is verified and applied. Do not automatically upgrade an existing nonempty Docker volume.

Current migration gate: hosted 0015 verified, development 0016 pending CI; use verified e9dbf63 only against hosted until 0016 is reviewed and applied.

Latest canonical migration 0016_refund_reconciliation is verified in isolated CI and applied to the empty hosted project. Current startup instructions: FINAL_HANDOVER.md. Older migration-gate entries above are historical.
