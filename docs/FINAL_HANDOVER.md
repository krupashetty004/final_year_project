# Verified final handover — AI Powered Retail Connect

## Release evidence
- Application: [46161646151](https://github.com/krupashetty004/final_year_project/actions/runs/46161646151), commit 1ff7f4c, 404 backend tests, five frontend tests, four Chromium portals, real synthetic seed, proactive worker, waste and readiness. PostgreSQL journey includes actual two-order batching, cumulative partial/full COD refunds, quantity-level damaged-goods write-off, preserved other reservations and no automatic sale/restock.
- Docker: [46161646196](https://github.com/krupashetty004/final_year_project/actions/runs/46161646196), same code: fresh 0018 migration, seed, restricted runtime role, full order through Nginx, protected proxy, private ports and Windows parser.
- Hosted Supabase: verified canonical 0017 and 0018 migrations applied to empty guarded target; head `0018_partial_damage`, 48/48 application relations RLS-enabled, zero grants to anon/authenticated/service_role, zero users/orders/refunds. No actual data seeded. Extension-owned spatial_ref_sys RLS and public pg_trgm/vector/postgis and st_estimatedextent advisories remain; direct backend ownership authorization is essential.
- Actual public speech pilot: [Tiny](https://github.com/krupashetty004/final_year_project/actions/runs/46160192102) and [Small](https://github.com/krupashetty004/final_year_project/actions/runs/46161370027), same 32 human read-speech samples. Auto WER 183.19% vs 65.86%; Small still weak for Kannada and Telugu. Exact reports in ml/experiments/public_speech_comparison.json. Prefer Small for optional local evaluation, never bypass transcript review.
- Additional public handwriting, whole-image grocery matching and actual regional road graph pilots committed; [workflow 46162117783](https://github.com/krupashetty004/final_year_project/actions/runs/46162117783) pending. They do not establish local retail-specific recognition or measured ETA. No source samples or weights committed.

## Start on your Windows computer (not remotely executed)
1. On D: pull the existing development branch with fast-forward only. Preserve private services/api/.env, D: venv and caches. Use FINAL_DEMO.md or separate DOCKER_DEMO.md. Do not run disposable CI against hosted data.
2. Run Setup and Check in PowerShell. Ensure hosted TLS and revision 0018_partial_damage. No additional hosted upgrade is required at this verified head. If env missing, use services/api/env.local.example, add private DATABASE_URL and unique JWT_SECRET locally.
3. Only if target is empty run Seed -Rebase, enter four distinct private passwords at prompts, and start Api and Web separately. Run Accept. Open http://127.0.0.1:5173. Four demo role emails are listed in FINAL_DEMO.md.
4. Demonstrate customer proposal/approval, merchant preparation, admin dispatch, rider pickup/arrival, customer receipt, two-order batching, return/refund, stock conservation, offline drafts. Use synthetic data and separate browser profiles, no real money.
5. Optional local speech/vision/semantic/OSRM models on D:; confirm actual inference or explicit fallback. Run Validate for frontend and non-disposable backend tests. Retain screenshots/logs with secrets and personal data removed.

## Acceptance boundary
Core academic commerce and AI orchestration are implemented and verified in isolated CI. Local Windows startup/private hosted seed cannot be certified remotely. All cash reconciliation is operator attestation only, no payment gateway. Missing parcels or unknown physical custody remain manual by design; no invented stock. Independent local retail speech, handwritten shopping lists, shelf SKU labels and observed delivery times remain necessary for real-world accuracy. Public benchmarks are limited; actual price elasticity remains unidentifiable from the synthetic sales history. Full native localization and extension security review remain outstanding. Optional RL/digital twin/federated experiments are not core release gates. No production readiness claim.

Current weighted engineering estimate: **99.15%**. This is not test coverage, model accuracy or an independently certified completion percentage.

## Verified visual pilot results
Run 46162117783: IAM handwriting 32 English lines, WER 90.12%, CER 53.30%; grocery 16 held-out whole images in eight classes, top-1 81.25%, top-5 100%, unknown rejection 10/16. Review remains mandatory. These are not field retail accuracy. Original regional road acquisition failed HTTP 502; archived-road pilot is a separate experiment. Exact reports: ml/experiments/public_visual_pilots.json.
