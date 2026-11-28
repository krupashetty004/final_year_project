# Remaining enhanced scope audit — 2026-11-28

Source: PROJECT_SPEC.md §§8–24, PROGRESS.md and verified Actions 46140607124. Status is evidence-based, not a new specification. The current tracker is 86.40%.

| Scope | Verified/implemented | Remaining acceptance evidence or work |
|---|---|---|
| Data engineering | Actual synthetic import in CI, separate synthetic research benchmark and collection templates | Hosted seed with private passwords; external dataset licenses, acquisition/preprocessing and independently consented samples |
| Inventory | FEFO checkout/stock operations tested; multimodal worker, reference/review queue and TSB replenishment implemented | Independent real SKU mAP/top-k/unknown/visible count evaluation, retail detector fine-tune, expiry-aware inventory reliability calibration, model selection in live forecasts |
| Pricing | Rule constraints and approval code, synthetic price response research | Real pricing approval scenarios, competitor signals, measured waste/profit/price stability; learned models not promoted |
| Shopping | Actual graph/solver/checkout and list consent tested; semantic adapter, saved lists, curated recipes | Actual embedding model/index, retrieval evaluation, explicit substitutions and full product comparisons, real handwriting recognition; maintain budget through final quote |
| Rural language | Four-language grammar tests and mocked ASR adapter, local TTS/ASR code | Real multilingual audio inference and WER/CER/entity scores; fuller brand/intent grammar, localized response and native review |
| Delivery | API-level dispatch/COD journey, straight-line OR-Tools fallback, local OSRM adapter | Actual road network inference, calibrated ETA, time windows, safe multi-order batching and post-pickup incident/refund recovery |
| Orchestration | Actual typed LangGraph and order approval, traces, bounded refresh | More recovery fixtures and static-vs-conditional comparative evaluation; local LLM inference; merchant proactive worker test pending in new CI |
| Portals | Build, typecheck, five frontend tests, API order journey | Newly added actual browser role and IndexedDB checks pending; broader accessibility, offline cold start/conflict resolution, real maps and localization |
| Security | Hosted 46 RLS relations, zero Data API table grants, session protection and tests | Extension advisory review, least-privilege backend SQL account, production TLS/proxy and rate-limit design |
| Deployment | Hosted migration head 0013 and CI seed/import passed | Local Windows startup, actual hosted seed, optional model install; reproducible Docker setup validation; no production readiness |
| Optional research | Synthetic baseline experiments | Digital twin, RL and federated feasibility are optional, never prerequisites for core acceptance |

Next verify new CI. Fix actual failures. Do not claim real model results from text or mocked tests. Host seed passwords must be entered locally, no hosted test fixtures. Model weights and real datasets stay on D:; no paid services.

Stage 17 part 5: budget and nearby competitor pricing code added; validation and hosted 0014 upgrade pending. Signed grammar and stale-price recovery checks passed. Browser runner compatibility corrected; actual Chromium and worker validation remain pending.

Stage 17 part 6: budget and competitor rule tests, seeded proactive worker and customer Chromium passed. Hosted 0014 migration verified. Remaining role/browser/offline and real model evidence pending; selector correction awaits CI.

Stage 17 part 7: real browser role and offline synchronization gate passed. New actual CPU semantic model/pgvector fixture CI pending; remaining independent data/model evaluations, Windows setup/seed, road routing, and advanced functionality still open.

Stage 17 part 8: model CI 46141911517 passed actual MiniLM CPU inference, pgvector indexing, hybrid retrieval, location/budget constraints, stale-vector exclusion and reindex. Model revision e8f8c211226b894fcb81acc59f3b34ba3efd5f42, fingerprint 543db7d820f60387ea9c449860be7ed9dd925dac0e67ae2f5df2c18139accce6. Eight synthetic fixture products and ten authored queries, index 5717.31 ms; lexical/semantic/hybrid recall@3 0.60/0.60/0.80; NDCG@3 0.763093 hybrid. Both code-mixed queries missed. Core CI 46141911493 also passed (114 backend, five frontend, four browser roles, offline synchronization, seeded worker). Added boundary-aware alias expansion for discovery and regression test; separate speech/vision CI for pinned multilingual Whisper tiny CPU and actual Tesseract English printed fixture. New runs pending; no claims of human speech, SKU detection, handwriting or real-world accuracy. No hosted changes.
