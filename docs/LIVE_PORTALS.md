# Live role portals

The default React route / and /live connect to FastAPI, not the legacy SQLite preview. Do not expose the Express preview publicly. /preview and the original merchant pages are preserved for development parity only.

Prerequisites: existing private services/api/.env; validate migration 0004 on a disposable database, then upgrade the intended Supabase database through Alembic. The database currently has no seeded catalogue. Public registration creates customers only. Owners, riders and admins must be provisioned securely by an administrator (seed/provisioning work pending).

Terminal 1 (services/api, activated venv): `uvicorn app.main:app --host 127.0.0.1 --port 8000`.
Terminal 2 (repository root): `npm run dev:live`.
Open the Vite URL. Vite proxies /live-api/v1 to /api/v1 on port 8000. For production builds configure an explicit reverse proxy for /live-api or VITE_LIVE_API_BASE_URL with appropriate backend CORS. Do not point it to Express. API requests are network-only; no offline live inventory assertions.

Customer: create account; select coordinates near seeded verified stores; search and add catalogue items or parse multilingual text; choose exact product, optimize, approve basket, confirm delivery quote and address, review COD, track or cancel; confirm receipt only after rider reports cash.
Owner: select owned store, analyze inventory, review forecast/reorder/pricing, approve or reject price, prepare confirmed orders.
Rider: enter location and capacity, opt into availability, accept assigned delivery, collect each store's products, report actual COD and arrival.
Admin: inspect accounts and stores, verify stores, confirm measured parcel weight and dispatch prepared orders.
All roles: refresh notifications and mark read.

Validation pending: npm run lint, npm run build, existing backend tests, and a full four-role browser journey. No test outcome claimed. Further features remain in PROJECT_SPEC.md and TASKS.md.

For code-only validation, run the manually triggered **Validate Retail Connect** GitHub Actions workflow. It installs the existing frontend lockfile and backend requirements, then executes type checks, build and focused unit tests; no hosted database secret is used. Existing hosted integration tests remain opt-in locally. An unconfirmed delivery can be resumed from order history after reload.
