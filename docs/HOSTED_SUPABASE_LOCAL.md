# Local frontend and API with hosted Supabase (no local PostgreSQL server)

Use the existing React/Vite frontend -> loopback FastAPI -> hosted PostgreSQL architecture. Do not add browser access to protected application tables, expose database passwords or change grants. The existing psycopg binary driver installs with the API requirements; no local PostgreSQL service or Docker is needed for normal application execution.

## Private local configuration

1. Preserve services/api/.env if it exists. Otherwise copy services/api/env.local.example to services/api/.env.
2. In the Supabase dashboard Connect dialog choose the **Session pooler** (port 5432, supports IPv4) or Direct connection if IPv6 works. Configure DATABASE_URL in the private API .env using the postgresql+psycopg driver, the exact dashboard host and username, the locally entered percent-encoded password, and sslmode=require (prefer verify-full with the correct trusted CA configured). Do not share or commit the string. Do not put it in a VITE_ variable. Do not use transaction pooler mode for migration/backup commands.
3. Preserve a valid existing JWT_SECRET or set a new unique private secret of at least 32 bytes. Changing it invalidates existing tokens. Keep CORS loopback only: http://127.0.0.1:5173,http://localhost:5173. SUPABASE_URL and public client keys alone are not substitutes for the PostgreSQL connection used by FastAPI.
4. From the existing D: workspace, run the following in PowerShell. Setup installs the project dependencies; Check is read-only and must report TLS=true and ready=true before starting. Do not automatically upgrade if Check reports a mismatch.

```powershell
cd D:\final_year_project
.\scripts\windows\retail.ps1 -Action Setup
.\scripts\windows\retail.ps1 -Action Check
```

Start separate terminals from the repository root:

```powershell
.\scripts\windows\retail.ps1 -Action Api
```

```powershell
.\scripts\windows\retail.ps1 -Action Web
```

Verify from a third terminal:

```powershell
.\scripts\windows\retail.ps1 -Action Health
.\scripts\windows\retail.ps1 -Action Accept
.\scripts\windows\retail.ps1 -Action Validate
```

Open http://127.0.0.1:5173. Validate disables disposable database integration tests; keep those tests in CI. Do not run seed, migration, or mutation tests against hosted data as a setup shortcut. The hosted database currently contains one account and no products, stores, inventory, batches, sales or orders. Existing guarded seed intentionally rejects nonempty application data; do not delete the existing account to bypass it.

## Verified baseline (2026-11-28)

Read-only hosted SQL returned 7/7 passed: TLS, Alembic 0018, 48 RLS-enabled application tables, no effective Data API table or column grants, five installed required extensions, valid role constraint, valid users primary and unique indexes. Reproducible check: database/checks/hosted_readonly_0018.sql. This baseline excludes extension-owned tables; managed PostGIS advisories remain, not a security certification. No hosted writes executed. CI run 46166220843 at 9c749d3 succeeded with 420 backend tests, nine frontend tests and all four Chromium portals. This is not validation of local unpushed changes or of a user-machine connection.

## Copilot role signup approval handoff

The accessible GitHub branch does not yet contain services/api/alembic/versions/0019_role_signup_approval.py. Do not invent a conflicting migration or force the remote branch over local edits. Preserve Copilot's login/signup and styling work. Publish the exact changes on a reviewable branch or commit before remote migration review.

Expected behavior: customer signup immediately usable, merchant (owner), delivery agent (delivery_partner) and additional admin signup pending existing-admin review; no tokens or protected access for pending/rejected applicants. Login role selector must be validated server-side, not authorize by selection. Preserve existing active/inactive account status and prevent unauthorized approval/self-approval. Do not change existing agent or commerce logic.

For 0019: review its exact source, test populated 0018 -> 0019 with synthetic existing accounts and sessions on disposable PostgreSQL in CI (not hosted), confirm RLS/grants, constraints, pending index, self-FK, backfill and rollback behavior, test all role flows and browser routing. Synchronize schema head checks (app.deploy, app.release_check and any hard-coded test/demo expectations) only with that reviewed migration. Backup and isolated restore rehearsal plus explicit authorization for hosted migration are required before DDL. Hosted migration tracking and canonical Alembic revision must agree; never stamp or bypass readiness checks. No new Supabase branch or paid service required.
