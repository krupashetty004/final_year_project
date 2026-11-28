# Evaluation

No experiments or model metrics have been verified. Do not treat synthetic results as real-world validation. Record baselines, data splits, configurations, measured metrics and limitations here when experiments run.

Synthetic SQLite inspection: 20 stores, 800 products, 50 customers, 10 delivery partners and 44,160 sales. Counts are not model evaluation. Forecast baseline unit tests passed; comparative metrics are pending.

Synthetic rolling one-day-ahead forecast experiment: test begins 2026-10-17, 200 series, 5,600 predictions, trained LightGBM versus baseline. MAE by unit: kg 1.2338 vs moving average 1.9115; pieces 1.0369 vs 1.6543. Detailed MAE/RMSE/WAPE and global dimensionless MASE and assumptions are recorded in ml/experiments/forecast_synthetic_200.json. Do not interpret pooled mixed-unit error as a physical quantity. The dataset hash is included in the machine-readable report. No multi-horizon or real data experiment has been run.

Recursive horizon evaluation: see ml/experiments/forecast_recursive_horizons.json. Data and model were held to a strict chronological cutoff; the saved artifact was not replaced. Cumulative 30-day MAE: kg LightGBM 14.06 vs TSB 13.36, pieces LightGBM 13.50 vs TSB 11.97. Synthetic sales, unknown stockouts, overlapping origins and the earlier evaluation-only model limit these results. Pricing snapshot feasibility: ml/experiments/pricing_snapshot.json; no measured demand response or profit outcome.

Vision: one actual ONNX inference on a CC BY-SA 4.0 shelf image by Alexander Davronov (https://commons.wikimedia.org/wiki/File:Grocery_store_shelf_in_Russia.jpg) yielded one broad generic detection, class 72, confidence 0.268, unknown SKU. This is a smoke test, not an annotated benchmark; no detection or recognition accuracy is established.

Shopping: ml/experiments/shopping_snapshot.json records one reproducible synthetic three-item scenario. Cheapest solution 93818 paise versus greedy 95415 and nearest single-store 94700, under hypothetical straight-line delivery charges. This is not a real-world delivery or general recommendation evaluation. OCR and CLIP experiments are smoke tests, not accuracy benchmarks; photo references and licensing details are recorded in IMPLEMENTATION_STATE.md.

Language/delivery/coordinator: nine focused unit tests passed. These validate selected text patterns, rider filtering and a proposal graph, not speech recognition, route accuracy, transactional consistency or real-world task success. No new model metrics have been measured.

Ten focused tests for mocked auth, owner isolation, route planning and read-only merchant intelligence passed. No PostgreSQL, live routing or end-to-end commerce testing has been performed.

PostgreSQL: opt-in live integration tests passed for customer registration/login and authorized TSB forecast, using rolled-back temporary data. These do not validate concurrent reservations, orders, other roles, production security or end-to-end workflows.

Commerce PostgreSQL tests: isolated transaction covered price/expiry checks, customer/owner isolation, cancellation and reservation release; a separate committed-fixture test covered two concurrent customers competing for stock and concurrent same-key idempotency. Test data was deleted or rolled back. No real orders, payment, delivery or real-world performance were evaluated.

Delivery lifecycle: added focused tariff, revenue allocation, validation and role tests. Tests have not been executed in the connector session. No observed routing accuracy, payment verification, concurrency or fulfillment performance claimed.

Live agents: added request validation, clarification, mocked server-offer and rounding tests; not executed. Read-only stock query returned no rows on empty hosted catalogue; no retrieval accuracy, checkout or pricing evaluation established.

Live role portal code added; no executed browser, build or end-to-end test results. A seeded database and migration 0004 are necessary for exercising fulfillment.

Synthetic import and stock operation contract tests added, not executed. No imported counts, observed sales, model metrics or concurrency outcomes claimed by this session.

Stage 5: real-audio JSONL evaluation harness and mock/grammar tests added. No speech recordings, model inference or evaluation results available in this connector session. WER/CER are calculated on normalized text; code-mixed subgroup is manifest-labeled; exact tuple F1 is not a substitute for separate quantity/unit metrics.

Stage 6 adds fusion/validation tests; not executed in connector session. Hosted public.vector column verified read-only; no actual reference corpus, detector fine-tuning, end-to-end inference, mAP, SKU accuracy, count error or latency metrics claimed.

Stage 7: review validation tests added; no executed runtime or actual training/evaluation results. Correction frequency and reference retrieval improvement require genuine held-out samples.

Stage 8 adds Precision@K, Recall@K, NDCG@K metric functions and ranking/consent contract tests. No human relevance labels, inference, runtime results or accuracy metrics available yet.

Stage 9: added mocked OSRM matrix tests, unreachable and fallback checks; not executed. Observed dispatch-to-arrival error endpoint requires actual timestamps and includes acceptance/wait, not GPS-confirmed travel error. No observed road route, on-time rate, assignment latency, workload balance or learned ETA metrics claimed.

Stage 10 adds deterministic mocked refresh and draft schema tests, sanitized tool-call timing and aggregate counts. Tests not executed; no observed agent success, recovery rate, model accuracy or latency claimed.

Stage 11 adds pure stock flag tests and operational worker counters. No test execution, real alert precision, sales uplift, waste reduction or measured scheduler latency claimed. Revenue and estimated gross profit are recorded sales arithmetic, not predicted impact; synthetic row counts exposed.

Stage 12 added repeat interval and list contract tests; not executed. No measured offline synchronization success, repeat prediction accuracy or shopping-list OCR accuracy claimed. Use chronological holdout for repeat dates and independent real printed/handwritten samples for OCR.

Stage 13 added address, initial price and provisioning contract tests; no runtime or browser execution, no usability metrics claimed. Sales chart reflects actual recorded rows including synthetic flags; no sales growth claim.

Stage 14 executed standalone seed-42 synthetic benchmark (ml/experiments/stage14_synthetic_benchmark.json): 33600 daily observations, 4000 censored days, 2520 delivery scenarios. Held-out one-day MAE kg ridge 1.316671 vs moving average 1.424123; pieces ridge 1.322821 vs moving average 1.398792. Simulated ETA MAE ridge 1.723982 min vs road constant speed 3.966506 min. Exact basket 96/140 budget feasible versus greedy 95/140. Report includes validation-selected parameters and full limitations. Actual standalone function executed; CLI, actual APIs, model weights for other agents, real data, real profit/waste and integration not evaluated.

Stage 15: read-only hosted permission/advisor audit executed. Added security boundary and session claim tests; database migration and full runtime test execution pending. No claim that hosted database vulnerabilities have been resolved. Existing PostGIS advisories remain open.

Stage 16 initial pass adds integration and schema grant checks and enables branch CI. Full CI results pending; no unexecuted pass or hosted migration claim.

Stage 16 actual results: [GitHub Actions run 46139803896](https://github.com/krupashetty004/final_year_project/actions/runs/46139803896), frontend lint/build success, 5 tests passed, 0 failed. Local exact-source forecast baseline pytest: 4 passed in 0.05 seconds. Backend job was in_progress when recorded; only completed successful individual steps are verified. No claim of browser or real model inference validation.

Stage 16 part 2 observed backend result: Actions run 46139803896, job 140962992843, 105 passed, 2 warnings in 6.27 seconds; clean database upgraded from 0001 to 0013. New full workflow and stock/household integration tests added, not yet executed at commit time. No inference accuracy or real business outcomes inferred.

Stage 16 part 3 verified [Actions run 46140061958](https://github.com/krupashetty004/final_year_project/actions/runs/46140061958): Actions run 46140061958 on 8911c7c: frontend frozen dependency install, TypeScript, build, 5 tests passed; backend compilation, isolated PostgreSQL migration head 0013_security_sessions, 107 tests passed in 8.22 seconds, 2 warnings, no skips or failures reported. Both added integration tests executed under RUN_LOCAL_DB_INTEGRATION=1. Authenticated HTTP journey includes graph and optimizer, reservation replay, delivery quote, preparation, assignment with explicitly straight-line fallback, pickup, COD, receipt replay, stock and revenue conservation, authorization and logout. Stock receipt/offline-sale replay, stale version, saved-list isolation and consent tests passed. No actual OSRM, speech, vision, embedding, LLM or browser E2E execution. No hosted schema changes.

Stage 17 added actual snapshot import verification and exact 0003→head upgrade CI; results pending at commit time. Last verified run remains 46140061958 (107 backend, 5 frontend). Hosted recheck confirms empty reviewed base; no hosted writes.

Stage 17 part 2: run 46140466810 frontend passed, exact 0003→0013 SQL executed, backend 106 passed/1 failed (schema privacy assertion). Offline SQL doubled PostgreSQL format placeholders (%I/%s became %%I/%%s), causing the migration's conditional grant loop to skip relations. Fixed 0013 before hosted application by constructing format placeholders via chr(37), added failing table diagnostics and explicit offline escape guard. Synthetic import was skipped by prior failure. New CI required; no hosted DDL or seed. Progress remains 84.50% until confirmed.

Stage 17 part 3: Actions run 46140607124 on 6ebfa9c: 107 backend tests passed in 6.28s (2 warnings), 5 frontend tests passed; corrected canonical 0003→0013 offline SQL, schema permission checks, actual tracked SQLite snapshot import, stock conservation, duplicate import rejection and four demo logins passed. Isolated import counts: users 81, stores 20, products 800, aliases 800, suppliers 20, inventory listings 975, batches 975, sales 44160, price history 975, competitor prices 855. On 2026-11-28 applied the exact CI-generated Alembic SQL body via Supabase migration transport `alembic_0003_to_0013_verified_ci_46140607124` with transaction guards for base revision, empty application tables and post-migration security. Direct hosted verification: head 0013_security_sessions, 46/46 application relations including alembic_version have RLS, zero table grants to anon/authenticated/service_role, zero users/stores/products/sales. Hosted seed not applied; user enters private passwords locally. Supabase transport records deployment history; Alembic remains authoritative schema revision. PostGIS extension advisories remain; no production readiness claim.

Stage 17 part 4: audited remaining scope against PROJECT_SPEC.md. Corrected terminal replan persistence, moved expired-reservation releases outside checkout conflict savepoint, rejected signed/ambiguous quantity punctuation, added real price-conflict and revision-limit API assertions and six grammar regressions. CI now adds isolated seeded proactive worker execution and real Chromium four-role login/logout, responsive customer locale/cart smoke and merchant IndexedDB offline capture/reconnect/exactly-once receipt/reload. Browser/worker checks are newly written, not yet executed. Hosted schema/data unchanged. 86.40% retained pending new CI evidence.

Stage 17 part 5: prior CI run 46141039408 confirmed 113 backend tests (8.43s, 2 warnings), 5 frontend tests, build/typecheck and new stale-price recovery/revision-limit and signed-request regressions. Browser install failed because pinned Playwright 1.52 does not support Ubuntu 26.04. Pinned CI runner to Ubuntu 24.04; browser and worker checks have not executed. Added 0014_order_budget to retain approved budget beyond transient agent snapshots and enforce final quote/confirmation, bounded order total, effective free stock excluding expired/unavailable/reserved batches, and recent verified exact-SKU competitor price median (two distinct other verified stores within 5 km, seven days, same synthetic provenance; rule-based competitive markdown up to 3%, existing price constraints and approval). Added regressions. New changes and migration await CI; hosted remains 0013 and unchanged. Weighted estimate 86.73% reflects prior verified recovery and grammar tests only.

Actions run 46141337439 on 0153e4c: frontend frozen install, TypeScript, build, five tests passed; isolated migration to 0014 and 114 backend tests passed (6.53s, two warnings), including final delivery budget enforcement and competitor pricing rule. Chromium installed; actual seeded import and four API logins passed; proactive worker checked five listings, zero failures/partials, unchanged stock/price/version snapshot; real customer browser role (mobile viewport, Kannada, catalogue, logout) passed. Merchant browser timed out locating the Your store dropdown; rider/admin browser and IndexedDB checks did not execute. Explicit translated accessible label, robust option readiness and independent role failure collection now committed, awaiting CI. Applied only the CI-verified canonical 0013→0014 SQL delta through Supabase migration transport with empty-target/revision/security guards on 2026-11-28. Direct hosted verification: 0014_order_budget, approved_budget_paise bigint exists, 46/46 application relations RLS, zero Data API role grants, zero users/orders. Hosted seed not applied. Existing extension advisories remain.
