# Decisions

- Preserve existing code and make FastAPI/PostgreSQL the target authoritative backend, per project specification.
- Use Alembic as schema migration authority for new databases, avoiding simultaneous PostgreSQL entrypoint initialization. Existing data volumes require a safe migration strategy; no volume has been removed.
- Work on D: as requested, avoiding large artifacts on C:.

- Delivery/COD: retain original reservation checkout, require a separate customer-confirmed delivery quote, operator-verified load and active rider. Cash report followed by customer receipt confirmation is a demo acknowledgment, not payment-gateway verification. Reserve until completion, forbid customer cancellation after first pickup, and commit batch consumption and sales atomically. Road routing and exceptions require subsequent work. Keep Alembic as sole schema authority.

- Live shopping uses server-derived FEFO sellable inventory and approved prices; lexical alias search and customer category history are the baseline, not semantic embeddings. Multi-stop ETA remains an estimate. Explicit SKU approval precedes checkout. Merchant pricing approval reruns the deterministic graph under an inventory lock, checks snapshot version and enforces whole-rupee feasible rounding.

- Live frontend is default / and /live with separate sessionStorage token and /live-api proxy to FastAPI. Express preview remains /preview with legacy API; do not expose it publicly. User role is server-derived from /auth/me. Customer signup activates directly; merchant, delivery-agent and administrator applications stay inactive until an existing active administrator approves them. All data writes require backend authorization.

- Demo seed is a one-time empty-target import, never a reset. Simulated snapshot reservations have no backing order and are cleared; placeholder references are excluded; only four privately provisioned demo accounts are active. Date rebase is optional and synthetic. Stock receipt and offline sale share checkout inventory locks and retain an append-only operation record.

- Stage 5 uses optional multilingual Faster-Whisper CPU int8 with local model directory and Silero VAD. Audio is transient, authenticated and bounded; no automatic downloading or cloud speech. Transcripts and stock drafts require explicit human review. TTS uses installed local browser/OS voices only.

- Stage 6 live vision uses bounded feature extraction in separate local worker; backend owns catalogue access. Require exact CLIP ONNX SHA-256 compatibility for reference vectors, not dimension alone. No automatic inventory update. Generic detector and heuristic score do not establish SKU accuracy.

- Stage 7 persists identity reviews independently of physical inventory operations. Retained sanitized preview is optional and removable; reference registration requires explicit provenance and consent. Limit retained scans and references to 100 each per store. Feedback queue is not validated training data. Never train on held-out reference/test images.

- Stage 8 uses optional local multilingual sentence encoder (384-d) separate from CLIP (512-d), fingerprint and source hash, exact search and RRF; lexical fallback is explicit. Recommendations use aggregate popularity and only opt-in individual history. Disabling personalization clears saved preference lists. No personalized prices.

- Stage 9 uses loopback-only OSRM to avoid sending delivery coordinates to shared public services; fallback is explicitly estimated, unreachable roads are not replaced by invented links. Bounded shortlist and workload penalty are engineering choices. Road routing never changes confirmed demo tariff. Reassignment before pickup only; after pickup record incidents and preserve custody. No automatic multi-order batching yet.

- Stage 10 approval references server-owned versioned proposal; conflict rolls back checkout savepoint and refreshes without expanding constraints or auto-approving. Max three revisions and one refresh per graph. Optional Ollama is loopback-only, opt-in, structured draft only; grammar and human review before use. No raw text persisted; exact location retained in short-lived resolved proposal until approval or cleanup. No direct model tools.

- Proactive scheduler is a separate opt-in local process, bounded batches and six-hour inventory review cadence, one-hour failure backoff. Alerts are daily deduplicated and acknowledgement does not imply resolution. Recommendations are not orders or price changes. Dispatch delays trigger operator review rather than automated release where physical custody is uncertain. Global session expiry and safe reservation release use existing transactional services.

- Stage 12 offline operations are preconfirmed immutable drafts in IndexedDB; no cached inventory is authoritative. One outstanding operation per account/SKU; original UUID and version replay only, never auto-rebase. Reconnect while authenticated; no offline login or cached credentials. Repeat suggestions are opt-in median interval estimates, not measured household consumption. Recipes are curated editable ingredient drafts.

- Stage 13 retains one React PWA; local interface language preference is independent from shopping speech language. Map schematic is offline/private, external OSM map is opt-in and discloses coordinates; no third-party tiles or fake road geometry. New merchant listing starts at zero stock, store starts unverified, admin provisioning restricted to owner/rider. Address book changes never edit existing order address snapshots.

- Stage 14 research generator is separate from canonical SQLite and hosted PostgreSQL, explicitly synthetic. Fixed chronological splits, validation-only ridge penalty selection, no mixing kg and pieces errors. No learned prices or ETA promoted to service; synthetic regression coefficient does not establish real elasticity. Exact basket enumeration is independent, not proof of live optimizer correctness.

- Stage 15 uses application-owned session records, not Supabase Auth identity; deny browser-role database grants and keep authorization in FastAPI. No blanket schema/extension mutation. JWTs issued before 0013 require re-login. Per-account fixed hourly HMAC bucket and per-process IP limiter are initial limits; not distributed IP protection. Auth maintenance explicit, no raw secrets/inputs in security logs. Production requires trusted reverse proxy with access logs disabled/redacted and TLS.

- Stage 16 CI uses disposable loopback retail_connect_test only, no hosted credentials or DDL; public repository standard Linux runner. Store pickup limit aligned between basket and checkout. Keep progress unchanged until executed checks support an increase.

- Stage 17 keeps Alembic as sole schema authority; CI renders 0003:head offline SQL and applies it to an isolated database to verify the exact upgrade. No hosted migration attempted before verification. Windows script never replaces private env, installs optional model weights, resets database or exposes services beyond loopback. Seed passwords generated only in disposable CI; hosted passwords entered privately.

- Stage 17 part 3: Supabase migration transport applied the exact verified canonical Alembic SQL body plus empty-target and security guards; the recorded Supabase migration is a delivery receipt, not a competing schema definition. Alembic head verified at 0013; no seed until user chooses private passwords locally.

- Stage 17 part 4: terminal replanning invalidates stale approval; expiry releases remain outside conflict savepoint. Browser smoke uses disposable seeded DB and in-memory randomized passwords, no hosted writes. No credit for unexecuted CI.

- Approved shopping budget is durable order data, not a transient proposal snapshot. Final delivery tariff cannot exceed it. Competitive pricing uses only recent verified nearby exact-SKU observations with matching synthetic provenance; no personalized price or causal elasticity claim.

- Stage 17 part 7: public model download is explicit only in isolated CI or local operator command, using safe files and pinned revision, no API auto-download or network inference. Actual model evaluation is a small synthetic fixture; no scores claimed before run.

- Live forecasting selects only deterministic baselines on common disjoint chronological validation blocks (maximum four; at least two and 28 training days); ties retain TSB and insufficient common evidence falls back. Missing targets excluded. Historical selection metrics are not unbiased future test or calibrated safety stock error. OSRM smoke uses artificial geometry only; no real location or public provider.

- Stronger speech comparison uses the unchanged five synthetic fixtures; no claim of independent quality. Generic COCO and CLIP smoke is separate from SKU recognition. Explicit public artifact acquisition, no paid inference or automatic runtime model download. Review AGPL obligations before any YOLO distribution.

- Keep speech models opt-in: Small did not improve fixture intent accuracy; no automatic promotion. Advisor ledger agreement is not physical accuracy; batch cost exposure is not realized loss. No automatic pricing, disposal, stock edits or supplier orders.

- Catalogue cache is exact-query, metadata-only, bounded and in memory during authenticated portal session; no cached prices, live stock or offline order mutations. Cross-store fulfillment uses existing atomic reservations and separate owner approvals; no cross-order batching. Earliest expiry ordering is a review aid, not predicted waste savings.

- Controlled research uses the same graph/solver with an internal refresh toggle only, not a customer API option. Visual-only comparison uses authored similarity scores, not measured CLIP performance; no automatic approvals or actual stock changes.

- Policy research is offline only: chronological frozen synthetic sales ranking and paired synthetic pricing simulation; no deployment or causal claims. Preserve all safety bounds and compare policies even if learned performance is worse.

- Separate local Docker database, no hosted connection, no automatic migration of unexpected existing revisions, new PG17 volume and explicit seed. Legacy routes disabled only for Docker build. No live model promotion based on synthetic policy outcomes.

- Docker API/worker use separate non-superuser role with server-side ownership checks and BYPASSRLS. No hosted role alteration. Regional alias ablation compares actual parser against restricted English lexicon on authored text; dispatch comparison uses same solver/candidates and explicitly labelled straight-line fallback.

- Return cancellation is admin-attested only, for verified sellable physical returns and no COD collected. Reuse existing incident audit and cancellation states, no migration. Cash/damaged/missing cases require manual reconciliation.

- Stage 19: fitted weekly fixed effects with regularized pooled trend, eligible only on dense observed history; promote per series only when common chronological MAE improves by >=5%. No untrusted artifacts; no automatic price changes. No-stock price review is deferred and approval expires after 24 hours.

- Explicit pack conflict caps heuristic score, flags barcode contradiction and keeps uncertain identity under merchant review. Product-first normalization only whole fields; no OCR digit guessing. Review agreement is descriptive and limited to recent store regions, not unbiased test accuracy.

- Stage 21: waste projections are read-only seven-day FEFO scenarios using observed sales rates, not calibrated forecast intervals; no incoming stock or hold release assumptions. Block inconsistent ledgers and incompatible units; bound API to 100 listings and 10000 batch rows.

- Stage 22: independently reconcile optimizer output before generating checkout lines; one bounded retry for invalid evidence, then fail closed. Quantize scenario demand to thousandths before allocation. Reject duplicate singleton and conflicting framing headers, check declared write body length.

- Stage 23: use fixed-IoU confidence-ordered matching for operational region evaluation, missed truth in end-to-end SKU denominators, null when no denominator. Do not label as mAP. Validate speaker split and byte duplicates before speech inference; report component recall against all expected items.

- Part 24: credential-free release check uses fixed loopback addresses, no redirects/proxies, bounded responses and no secret output; reports failed readiness rather than claiming full deployment. Preserve extension objects pending compatibility/security review.

- Optional admin dispatch duration constraint uses solver time zero and destination deadline with independent post-solver verification. It is an estimate only, no promise of arrival, no persisted customer scheduling or cross-order batching.

- Part 26: whole-rupee price rounding is optional, never reverses proposal direction, and falls back to exact valid paise when necessary. Pre-first-positive-sale days are unknown rather than zero observations; later zero recorded sales are not evidence of zero demand. No new schema or learned price-response promotion.

- Part 27: merchant recommendations and approval fail closed on batch/hold discrepancies or mismatched store/product IDs; no automatic stock correction and no claim of physical accuracy. Legacy pricing rounding tests must not permit reversing a recommendation's direction.

- Part 28: permit operator-attested exact full physical COD cash return only before customer receipt and after verified sellable parcel return. Reuse cancelled status with distinct audit/notification; no gateway or real payment action. Completed sales, damaged, missing or expired goods remain manual. Simulated rule pricing permits valid paise, rather than requiring whole rupees when direction preservation prevents it.

- Part 29: bounded two-order preview is deliberately advisory. Exhaustively rank permutations of up to six unique pickups followed by both drops, check combined capacity and separate estimated deadlines. Preserve one-active-delivery-per-rider constraint; no new assignment, price, inventory, custody or payment mutation.

- Part 30: permit exactly two declared group orders per active rider with guarded schema membership; no unrelated active deliveries. Group lock after own order lock serializes per-order custody; replay locks both order rows first. Require both accepts, all pickups and first delivery settlement before second arrival. Preserve separate COD, fees and inventory; estimates are not guaranteed; batch release/cancellation can change route. New migration not applied hosted pending isolated CI.

- Part 31: completed full COD refunds are separate audit records and payment state; no automatic restock or real payment. Pre-receipt damaged entire returned parcels are explicitly segregated and written off against original reservations; no sale. Other holds preserved. 0015 hosted migration verified, 0016 awaits CI.

- Part 31 acceptance: 0016 tested and hosted synchronized; completed full COD refund preserves gross sales and no automatic restock. Public benchmark uses immutable four-language SIB-FLEURS derivative and reports general WER/CER, not retail intent.

- Final: preserve per-resolution refund rows and lock order/payment before calculating cumulative balance. Persist exact damaged reservation quantity and release only physically returned sellable remainder. No payment initiated, no automatic completed-sale stock reentry; missing goods remain manual. Public speech review mandatory; weak regional accuracy not obscured.

- Stage 18: preserve existing user access as approved by default in migration 0019. Only active administrators may approve or reject pending non-customer applications; row locking, database checks and approver/timestamp fields protect and audit decisions. Rejected users can reapply while remaining inactive. Validate migration on disposable PostgreSQL before any deployment; do not alter the hosted database without explicit approval.
