# Tasks

- [ ] T0 Audit remaining code, auth, data counts and objective traceability (P0; no dependency).
- [ ] T1 Verify migration on fresh PostgreSQL and existing-volume upgrade path (P0; migration repair; integration test).
- [ ] T2 Secure authentication, authorization and configuration (P0; audit; cross-store rejection tests).
- [ ] T3 Implement transaction-safe inventory and checkout (P0; T1, T2; concurrent reservation tests).
- [ ] T4 Implement and evaluate inventory recognition and forecasting (O1; T3; real inference and reproducible metrics).
- [ ] T5 Implement constrained pricing and merchant approval (O2; T3; constraint tests).
- [ ] T6 Implement grounded shopping and basket optimization (O3; T3).
- [ ] T7 Implement multilingual voice shopping (O4; T6).
- [ ] T8 Implement delivery assignment and routing (O5; T3).
- [ ] T9 Integrate coordinator and role workflows (O6; T4-T8; end-to-end tests).
- [ ] T10 Evaluation, security and deployment documentation (T1-T9).

- [x] T4a Train and compare CPU forecasting baselines and LightGBM on a chronological synthetic holdout; save metrics and local artifact. Multi-horizon evaluation, stockout modelling and integration remain open under T4.
- [ ] T1a Install or configure PostgreSQL 16 with pgvector (and PostGIS for planned geo features) on D:, then verify migrations; see LOCAL_POSTGRES.md.

- [x] T4b Evaluate recursive 7/14/30 day forecasts against baselines by unit using earlier-cutoff rolling origins; store results and validated input contracts.
- [ ] T5a Integrate merchant approval and transactionally enforce price constraints; gather suitable price-variation data for modelling. Rule proposals and feasibility evaluation exist, but are not live.

- [ ] T4c Curate licensed annotated retail images and SKU reference photos; validate OCR/CLIP inference and evaluate recognition. Generic ONNX detector smoke-tested; matching heuristics and review contract remain uncalibrated and review is not persisted.
- [ ] T6a Build real catalogue retrieval and basket optimization; transactional availability and prices must be revalidated on authoritative backend.

- [ ] T4d Validate CLIP/OCR using independently photographed labelled SKUs and perform retail detector fine-tuning; SKU-110K conversion and instructions are prepared but not run.
- [ ] T6b Integrate shopping optimizer with live authorized stock/price, expiry checks, substitution approval and frontend. Synthetic snapshot, lexical baseline and one optimization scenario exist.

- [ ] T7a Expand and evaluate limited multilingual text parser; add actual speech inference and audio tests.
- [ ] T8a Replace straight-line rider estimate with verified road routing and assignment lifecycle.
- [ ] T9a Expand read-only proposal graph to authorized, self-correcting five-agent workflow; add persistence and human approval integration.

- [ ] T2a Complete secure auth migration, distributed rate limits, staff permissions and cross-store isolation across all endpoints; tests currently use fake DB.
- [ ] T8b Integrate multi-stop routing with road network and transactional rider assignment; straight-line OR-Tools route exists.
- [ ] T9b Integrate merchant proactive graph with authorization, persistent execution history and approval; current graph uses supplied data only.

- [ ] T1b Inspect restored Supabase project dwkpwriofssxmlgvyfyt before any migration; reconcile schemas, RLS, data and extension locations using docs/SUPABASE_GAP.md.

- [x] T1b Reconcile existing hosted initial migration with Alembic after schema inspection; secure Alembic version table. Further constraint/default review and all transactional migrations remain open.
- [ ] T2b Configure a private JWT_SECRET in services/api/.env; replace privileged backend role with least privilege after authorization/RLS design is verified.
- [ ] T1c Review Supabase advisors, extension exposure, indexes and future fresh-schema RLS; automatic review rejected broad RLS change, and hosted application tables already have RLS.

- [x] T3a Add PostgreSQL FEFO reservations, idempotent customer checkout, cancellation and merchant preparation with owner checks; real PostgreSQL isolation and concurrency tests passed.
- [ ] T3b Complete delivery/payment lifecycle, inventory consumption and sales on actual delivery, scheduled reservation expiry, notifications and partial-fulfillment recovery. Merchandise total currently excludes delivery charges.
- [ ] T9c Integrate transactional commerce with five-agent coordinator and all four role-based portals.

- [ ] T3c Validate new 0004 delivery/COD migration and fulfillment services on disposable PostgreSQL; verify concurrent completion, rollback, cancellation and exact sales totals. Implementation added; tests not executed.
- [ ] T8c Road matrix integration, post-pickup incident recovery and capacity calibration. Existing route is explicitly an estimate.

- [ ] T6c Validate live PostgreSQL catalogue/offer queries and five-node shopping proposal on seeded test fixtures, including stale basket recovery and explicit SKU choices. Code added; runtime tests pending.
- [ ] T5b Validate owner-approved live pricing, concurrent version checks, price history and approval audit. Code added; runtime tests pending.

- [ ] T9d Run frontend TypeScript/build and four-role browser journey against seeded PostgreSQL with 0004 migrated; initial live portals implemented but unverified.
- [ ] T9e Complete merchant stock editing, admin role provisioning and audits, catalogue moderation, maps, advanced localization, voice and image workflows.

- [ ] T3d Validate 0005, stock receipt and offline sales with concurrent checkout and duplicate operation tests.
- [ ] T4e Execute synthetic snapshot dry run and empty-target import; verify counts, demo logins and stock invariants. Data acquisition and real samples still pending.

- [ ] T7b Install optional speech model and dependencies on D:, run real multilingual/code-mixed consented speech tests, report actual WER/CER and entity/quantity/unit metrics. Local ASR and voice UI code added; no inference executed.
- [ ] T7c Broaden language grammar, localize all portal UI, evaluate code-mixed speech, merchant drafts and TTS availability.

- [ ] T4f Test live scan gateway and scoped pgvector retrieval with actual labeled reference images, evaluate SKU top-k, unknown rejection, visible count and latency. Code integrated; tests pending.
- [ ] T4g Stage 7: persistent authorized references, image review records, correction feedback and explicitly confirmed stock workflows.

- [ ] T4h Validate migration 0006, owner isolation, review replay/concurrency, preview withdrawal, reference deduplication/deletion, real image retrieval and feedback consent. Implementation committed; tests pending.
- [ ] T4i Curate independent verified feedback labels and train/evaluate only after consent and split leakage checks; no automatic retraining.

- [ ] Stage 8 validate migration 0007, explicit model installation and catalogue indexing, local semantic retrieval and opt-in/out isolation against seeded DB. Human-labelled multilingual retrieval evaluation pending.

- [ ] Stage 9 validate 0008 and local OSRM using actual OSM region graph; test directed/unreachable paths, fallback, concurrency, release and cancellation audit consistency. Real ETA error and workload evaluation pending.
- [ ] Implement safe multi-order batching only with per-order custody, capacity and cancellation invariants; collect delivery time windows and real delivery data. Post-pickup incident resolution remains manual; do not silently release reserved goods.

- [ ] Stage 10 validate 0009, concurrent session approval, savepoint rollback, stale-stock/price conflict and same-constraint replan, expired revision denial, optional local model failure and draft validation. No tests executed.
- [ ] Stage 11 global session snapshot retention sweep, proactive event workflows and unified operational audit coverage.

- [ ] Stage 11 validate migration 0010, concurrent worker execution, due-queue fairness, alert deduplication, scoped acknowledgement, proposal limits, retention cleanup, prepared-order custody and actual scheduled run. No tests executed.
- [ ] Evaluate alert precision/recall, false alerts, simulated stockout/waste effects and worker latency on labelled/reproducible data; no measured business benefits yet.

- [ ] Stage 12 test IndexedDB persistence/reconnection/account isolation, response-loss idempotency, stale version blocking and server reconciliation; offline cold start and explicit conflict resolution UI pending.
- [ ] Validate 0011, saved-list isolation, repeat prediction opt-in/opt-out, real printed/handwritten OCR and catalogue grounding. Actual repeat purchase and OCR metrics pending.

- [ ] Stage 13 validate 0012, address isolation and quote revalidation, onboarding, listing price/stock constraints, admin-only account provisioning, role-scoped analytics/history, browser accessibility and responsive layouts. Review regional translations with native speakers; complete remaining localization, full map geometry/Leaflet and additional portal features.

- [x] Stage 14 execute standalone synthetic benchmark and record actual chronological held-out comparisons (research only).
- [ ] Run Node CLI export locally and verify reproducibility; verify external dataset licences/revisions/size and collect permitted samples; evaluate actual vision, speech, retrieval, transactional agent and road routing. No production model promotion without independent evidence.

- [ ] Stage 15 validate 0013 in disposable PostgreSQL including grants, session cap, revoked/expired token, concurrent login/password change, per-account rate limit, auth retention and role isolation; then review hosted application. Extension advisories unresolved; disable unused Data API via dashboard after operator verification. Dedicated backend role and proxy/TLS hardening pending.
- [ ] Stage 16 run full frontend/backend CI and disposable PostgreSQL end-to-end tests; fix blockers before deployment.

- [ ] Stage 16 inspect actual CI outcomes and repair failures; verify full customer→merchant→rider→receipt flow, role isolation, migrations, optional workers, browser/PWA and production readiness. CI setup and targeted source fixes committed.

- [x] Stage 16 verify frontend CI lint/build/test and local forecast baseline tests (run 46139803896).
- [ ] Stage 16 finish backend CI and resolve failures before declaring stage complete; actual browser and full fulfillment workflow tests remain outstanding.

- [x] Verify initial backend CI: 105 passed and migration head 0013 confirmed in disposable database (run 46139803896).
- [ ] Verify new full authenticated order journey, stock/household integration tests and pickup-lock change in subsequent CI. Browser E2E and hosted upgrade remain pending.

- [x] Stage 16 latest CI: full authenticated order journey, stock/household integration and pickup-lock change passed on disposable PostgreSQL (run 46140061958).
- [ ] Stage 17 validate deployment instructions and local bootstrap, canonical hosted migration strategy, seed, actual browser and optional model setup/evaluation. Retain open scope gaps and avoid unverified completion claims.

- [x] Stage 17 prepare Windows setup/start/check scripts, reviewed upgrade and seed procedure, current README and final demo guide.
- [ ] Verify new CI upgrade SQL and actual snapshot import/login results; only then consider hosted canonical upgrade. Confirm hosted head and permissions afterward. Seed via private locally entered passwords; never commit passwords.
- [ ] Run Windows smoke, browser and optional model/OSRM setup, confirm all remaining acceptance criteria.

- [ ] Verify repaired offline SQL security loop and actual snapshot import in fresh CI; do not deploy failing prior artifact.

- [x] Corrected exact upgrade and tracked seed CI passed (46140607124).
- [x] Hosted canonical Alembic upgrade to 0013 completed, postflight and direct permission checks passed.
- [ ] Initialize hosted synthetic dataset with private locally entered passwords; Windows smoke/browser, local model and OSRM evaluation remain outstanding.

- [ ] Verify Stage 17 part 4 real Chromium and seeded proactive worker, stale-replan and signed-request regressions in CI; local model/OSRM and broader advanced features remain pending.

- [x] Stage 17 part 5 verify signed grammar and stale proposal recovery (113 tests passed on 46141039408).
- [ ] Verify Ubuntu 24.04 browser/worker run, migration 0014, budget protection, effective stock and competitor-aware pricing; apply 0014 to hosted target only after verified CI.

- [x] Verify 0014 isolated migration, approved budget and pricing rule regressions, actual seeded proactive worker and customer Chromium smoke (46141337439).
- [x] Apply verified 0014 delta and confirm hosted permissions.
- [ ] Re-run independent four-role browser tests, merchant offline synchronization and reload; diagnose remaining failures. Actual model and OSRM checks remain pending.

- [x] All four real Chromium portal tests and offline IndexedDB reconnect/replay/reload verified (46141649275).
- [ ] Verify actual pinned local semantic encoder/pgvector CI report; independent multilingual relevance, speech, vision and road-network validation remain outstanding. Hosted seed and Windows startup still require local execution.

- [x] Verify actual semantic model and pgvector integration (46141911517), preserve measured fixture report.
- [ ] Verify updated code-mixed retrieval and new actual speech/OCR smoke; independent labelled human audio, product images, local road routing, hosted seed and Windows startup remain open.

- [x] Verify real synthetic Whisper/Tesseract execution, code-mixed retrieval regression and core CI (46142170185, 46142170086, 46142170042).
- [ ] Verify live chronological forecast selection and synthetic local OSRM engine CI; compare stronger ASR on independent consented human audio before promotion; regional OSM routing and real vision metrics still open.

- [x] Verify live chronological forecast selection and full application regression (46142411218).
- [ ] Verify corrected OSRM registry, actual Whisper Small comparison and generic visual detector/CLIP smoke. Independent consented speech, SKU accuracy and actual regional road tests remain required.

- [x] Verify actual OSRM, YOLO/CLIP and Whisper Small comparison (46142682049, 46142682084, 46142682083).
- [ ] Verify new merchant advisor, then close remaining safe remotely testable gaps; independent speech/SKU data, actual regional roads, real-world pricing/ETA evaluation and Windows seed/startup remain pending.

- [x] Verify merchant business advisor against seeded disposable PostgreSQL (46142961610).
- [ ] Verify offline catalogue and collaborative two-owner fulfillment journey plus earliest expiry priority; no cold-start or real stock claim.

- [x] Two independently owned stores complete authenticated multi-store journey (46143229413).
- [ ] Verify corrected advisor SQL, exact expiry regression, offline catalogue browser and controlled research report. Independent model accuracy and local deployment remain pending.

- [x] Corrected advisor and offline catalogue verified; controlled agent/fusion comparison executed (46143489546).
- [ ] Verify chronological recommendation and simulated pricing report; repair and execute reproducible Docker deployment; remaining independent evidence and Windows hosted seed/startup pending.

- [x] Execute chronological recommendation and paired pricing simulation (46144372913).
- [ ] Verify fresh Compose container startup, proxy logins, seed and Windows parser. Windows runtime and independent accuracy remain pending.

- [x] Verify prior application, speech/OCR and Windows parser (46144672905, 46144673066, 46144673040).
- [ ] Verify corrected Compose build/runtime role, numerical grammar, regional alias and dispatch comparisons. Hosted and actual Windows runtime remain unchanged.

- [x] Fourteen new ambiguous numerical intent regressions and Windows parser verified.
- [ ] Corrected local Compose and runtime role validation (46145168351).
- [ ] Regional alias and dispatch comparison report, latest complete core workflow (46145168366).

- [x] Verify full core and actual regional/dispatch experiments (46145168366).
- [x] Verify local Docker restricted DB role and actual seed/proxy role logins, repeated migration (46145168351 steps passed).
- [ ] Verify corrected actual port binding checks and full container order journey in next CI; hosted seed and actual Windows runtime remain pending.

- [x] Full Docker order journey and private ports verified (46146611122).
- [ ] Verify guarded return cancellation API and UI regression in latest CI; paid/damaged/missing returns require manual handling.

- [x] Verify post-pickup recovery (46146914387) and locally execute learned seasonal trend, aggregate quality and pricing constraints (11 tests).
- [ ] Verify updated live selection, actual source audit and pricing approval/expiry/replay against full CI. Independent field data and local deployment remain pending.

- [x] Stage 19 full CI and source audit verified (46147456340); Stage 20 recognition helpers 21 local tests passed.
- [ ] Stage 20 live fusion, product-first parser and merchant review metrics full CI. Independent speech/handwriting/SKU samples remain pending.

- [x] Execute 11 FEFO waste scenario regressions with 500 randomized cases.
- [ ] Verify Stage 21 waste API/merchant UI/seed integration. Independent field data, Windows startup and hosted private seed remain pending.

- [x] Stage 22 local 28 tests: independent basket reconciliation, fractional waste conservation and header framing.
- [ ] Verify repaired seeded waste integration, graph recovery and security middleware in next CI; local Windows, hosted seed and independent field evaluation remain outstanding.

- [x] Verify stage 22 full core CI and corrected waste integration (46148554192).
- [x] Execute 21 shelf and speech evaluation helper regressions.
- [ ] Validate new evaluator integration and perform final handover; independent data and operator-local tasks remain open.

- [x] Verify full core and speech/OCR CI at 333ed4f, fresh hosted read-only audit, 11 release-check tests and handover.
- [ ] Verify new release-check CI integration, current Docker rebuild, operator Windows/hosted private seed and independent field data.

- [x] Verify latest release-check integration and Docker rebuild (46149262494/46149262391).
- [x] Execute 18 optional dispatch window helper tests.
- [ ] Verify route limit API and actual Docker release check; local Windows/seed and independent field evaluation remain outstanding.

- [ ] Stage 18: validate `0019_role_signup_approval` against disposable PostgreSQL, then run four-role signup/login/approval browser coverage and release checks. Hosted database is unchanged; do not migrate it before isolated validation and explicit operator approval.

- [x] Verify route limit, current Docker and artificial OSRM integration (46149624313/46149624349/46149624316).
- [x] Execute 21 pricing direction and observed-history helper tests.
- [ ] Verify updated live forecasting and pricing integration in CI; operator Windows/private seed and independent field validation remain open.

- [x] Execute ten ledger consistency helper tests with 1,000 randomized cases; correct conflicting legacy pricing test.
- [ ] Verify corrected pricing/history and merchant ledger integration in CI; paid/damaged returns, cross-order batching, actual Windows/private seed and independent field evaluation remain open.

- [x] Verify 299 backend pytest cases, including merchant ledger recovery, in 46150222759; offline pricing research gate failed.
- [x] Execute 15 cash-return eligibility helper tests; update exact-paise simulation policy.
- [x] Verify revised pricing experiment, cash-return HTTP regression, frontend build and Docker (46150489388/46150489373). Damaged/completed-sale returns, live cross-order assignment, Windows/private seed and independent field evaluation remain open.

- [x] Execute 12 bounded batch-planning tests.
- [x] Verify batch preview API, frontend build and Docker/road workflows (46157159011/46157158984/46157159062).

- [x] Implement actual two-order assignment and execute 20 focused custody-policy tests.
- [x] Verify 0015 migration, database guard, full two-order HTTP journey and browser integrations (46159234488); hosted 0015 applied and audited.

- [x] Implement full completed COD refund and whole damaged-parcel write-off; 24 local helper tests.
- [x] Validate 0016 migration, refund/write-off integration and current Docker (46159731013/46159731166); hosted 0016 applied and verified.

- [x] Execute six public speech metric/sample tests.
- [ ] Obtain actual public human read-speech metrics; independent retail/handwriting/SKU/ETA evidence and local Windows/private seed remain open.

- [x] Actual Tiny and Small public speech comparison; persist reports without source audio/transcripts.
- [x] Implement and verify cumulative partial refunds and partial damage in CI; apply 0017 and 0018 to guarded hosted target and audit access.
- [ ] Public field pilots 46162117783, operator Windows/private seed, consented retail field evidence and extension review remain outstanding.

- [x] Native Windows setup/validation/fail-closed startup (46163004687).
- [x] Archived Bengaluru actual OSM regional road-network pilot (46163487242); not measured ETA.
- [x] Expanded locale controls and confirmation labels; eight frontend tests and build pass (141036173961).
- [ ] Latest full core/browser and Docker result, private Windows hosted startup/seed, consented field evidence and managed extension security review.
- [x] Four-role seeded browser integration and core CI restored (46163604257); 420 backend and eight frontend tests.
- [x] Supporting portal localization lint/build and nine frontend tests (141043835378).
- [ ] Public annotated shelf detector pilot inference, current full core workflow, operator-local healthy startup/seed, native-speaker/field review and managed extension security.

- [x] Actual public annotated shelf detection pilot; five metric tests and paired real model inference (46166221014).
- [x] Current real speech and OCR smoke (46166220849).
- [ ] Independent local SKU identity/field validation, native-language review, actual measured ETA and user-machine hosted acceptance; managed extension advisories remain open.
- [x] Integrate storefront typo correction and same-store biryani bundles into the primary customer search.
- [ ] Verify the storefront against a populated active local catalogue after approved demo import.
- [x] Verify current Windows-to-WSL API readiness at revision `0019_role_signup_approval`.
- [x] Redesign the four role workspace structures, add scoped merchant listing and photo workflows, and validate additive catalogue import on disposable PostgreSQL.
- [x] Pass local Chromium four-role checkout, delivery, photo and approval workflow and capture the requested responsive viewports using the disposable catalogue.
- [ ] Apply synthetic demo data to the active local database after explicit operator approval.
- [ ] Validate physical camera capture and optional voice, OCR and semantic model behavior on the target device.
