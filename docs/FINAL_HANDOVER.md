# Final handover — 2026-11-28

## Evidence baseline
- Core: [46148863608](https://github.com/krupashetty004/final_year_project/actions/runs/46148863608), commit 333ed4f: 238 backend tests, five frontend tests, four Chromium roles, tracked seed, waste and worker, offline and transactional checks passed.
- Speech/OCR: [46148863596](https://github.com/krupashetty004/final_year_project/actions/runs/46148863596), actual CPU inference on generated speech and printed OCR fixture. Not human speech or handwriting accuracy.
- Earlier container baseline: [46146611122](https://github.com/krupashetty004/final_year_project/actions/runs/46146611122), actual Nginx/COD order and restricted runtime role, private host bindings. Do not imply latest revision has been rebuilt until a fresh run.
- Hosted read-only recheck: 0014_order_budget, 46/46 application relations RLS enabled, no Data API grants to anon/authenticated/service_role; zero users/stores/products/sales/orders. Extension advisor issues remain: spatial_ref_sys RLS, public pg_trgm/vector/postgis, st_estimatedextent security-definer overloads. Backend direct connection ownership checks are essential.
- New release checker: 11 local unit tests passed, actual operator runtime and updated CI pending.

## Operator acceptance (do not mark until executed)
1. On D: pull development/complete-agentic-platform with fast-forward only. Preserve existing env/venv/caches. Use FINAL_DEMO.md or DOCKER_DEMO.md, not both for the same database.
2. Windows Setup, Check; confirm 0014. Only when empty run Seed -Rebase, choose private passwords, start Api and Web separately. Never paste secrets in chat. Docker uses its own volume and separate private secrets.
3. Run Windows -Action Accept (schema readiness, DB health, frontend document, unauthorized live proxy); Docker run from services/api: python -m app.release_check --mode docker. JSON shows only booleans and scope, no secrets. HTTP GETs only; does not certify authentication or actual browser rendering.
4. Sign into the four demo roles with private credentials, complete the FINAL_DEMO.md walkthrough (separate browser profiles), verify an offline draft and reconnect, record synthetic order and stock conservation. Do not run CI fixture mutation on hosted database.
5. Configure only needed local AI weights/services on D: and verify actual inference or explicit fallback; no automatic model downloads or paid APIs. Record actual model licenses and hashes.
6. Run Validate and record OS/Python/Node/Bun versions, Git commit, date, test counts, screenshots with personal data removed, and failures. Keep private evidence outside Git.

## Acceptance boundary
Implemented and tested core software is demonstrable in isolated CI. Actual Windows startup and hosted seed are not remotely executed. Independent consented human speech, handwritten shopping lists, shelf SKU labels and measured regional road/delivery data remain necessary for field accuracy claims. Real pricing elasticity cannot be identified from the tracked synthetic snapshot (zero price-varying series). Learned pricing stays simulation-only; optional Ollama inference, cross-order delivery batching, damaged/missing/paid return reconciliation, full native localization and production security remain limitations. No real payments or production launch. Optional RL/digital twin/federated research is not a core gate. Follow PROJECT_SPEC.md and collection templates, do not fabricate completion.

Weighted estimate at this checkpoint: 98.20%, not test coverage. Remaining work is explicitly not signed off.
