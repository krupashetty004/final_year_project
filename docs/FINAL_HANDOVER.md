# Verified handover — Stage 17 part 31

## Current release
- Code baseline f41d691: [application CI 46159731013](https://github.com/krupashetty004/final_year_project/actions/runs/46159731013), 370 backend tests, five frontend tests, four Chromium roles, full two-order fulfillment, full COD refund and damaged whole-parcel write-off regressions. [Docker CI 46159731166](https://github.com/krupashetty004/final_year_project/actions/runs/46159731166) passed current 0016 seed, proxy, restricted role, full order, loopback-only ports and migration replay.
- Hosted project: canonical `0016_refund_reconciliation` applied after isolated CI; 48/48 application relations RLS-enabled; no Data API table grants; batch guard active. All hosted app data empty; four demo logins not initialized. Extension-owned spatial_ref_sys/public PostGIS, pg_trgm, pgvector and st_estimatedextent advisories remain. No production security certification.
- Core software runs without paid services. Data fixture is synthetic; gross historical sales remain gross after refunds. No real payment transfers, delivery-time guarantees, or independent model-accuracy claims.
- External general human-speech pilot is separate from retail intent validation. See docs/EVALUATION.md and collection templates; no audio or transcripts committed.

## Operator acceptance (not remotely executed)
1. Clone/pull development/complete-agentic-platform on D:. Keep private env/caches and user changes. Review FINAL_DEMO.md for Windows or DOCKER_DEMO.md for a separate local container database.
2. In PowerShell from the repository root run ` .\scripts\windows\retail.ps1 -Action Setup`, then `-Action Check`. Ensure TLS for hosted and exact revision 0016_refund_reconciliation. Do not run unreviewed migrations or disposable integration fixtures against hosted data.
3. Only if target remains empty run `-Action Seed -Rebase` and enter the four distinct passwords privately. Start Api and Web in separate terminals; run `-Action Accept`. Open http://127.0.0.1:5173; check customer, owner, delivery_partner and admin in separate sessions. Docker uses its own local DB and http://127.0.0.1:3000. Existing Docker volumes require explicitly reviewed backup/upgrade; never delete data as a default.
4. Follow FINAL_DEMO.md for checkout, preparation, delivery, receipt, batch assignment, returns, stock and offline synchronization. Capture evidence without personal data; record actual Windows runtime versions and failures.
5. Optional local vision, speech, embedding and regional OSRM weights/data on D:; verify actual model licenses, outputs, hashes and failure modes. Independent consented human grocery speech, handwriting, labelled shelf SKU and measured regional delivery samples remain necessary for field accuracy.
6. Confirm all four private demo logins and local runtime acceptance before college demonstration. Never paste passwords or database URL in chat.

## Scope not signed off
Partial/missing or partially damaged parcel reconciliation, partial refunds, full native localization, real-time payment gateways (explicitly out of scope), independent field model training/evaluation, price elasticity without variation, measured ETA, actual Windows startup and production extension hardening remain limitations. No automatic restock after completed refund; merchant stock receipt only after physical sellability verified. No additional artificial completion credit.

Current weighted engineering estimate: 98.96%, not test coverage or field accuracy.
