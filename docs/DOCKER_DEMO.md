# Local Docker demonstration (separate from Supabase)

This stack creates a NEW dedicated PostgreSQL 17 named volume; it never uses the hosted connection or existing PG16 volume. No database or API ports published; web listens only on 127.0.0.1:3000. Docker Desktop/Engine with Compose v2 required. Use Docker Desktop settings to move its disk image to D: before installation/build if needed. No models included.

Generate three distinct private random hex values (at least 48, 48 and 64 hex characters) and place in ignored .env.docker:
    RETAIL_DOCKER_DB_PASSWORD=<48 random hex characters>
    RETAIL_DOCKER_APP_PASSWORD=<48 random hex characters>
    RETAIL_DOCKER_JWT_SECRET=<64 random hex characters>

Keep them private. Use URL-safe hex only. Do not reuse your Supabase password or existing JWT secret. Example PowerShell generation: [Convert]::ToHexString([Security.Cryptography.RandomNumberGenerator]::GetBytes(32)).ToLowerInvariant() (PowerShell 7). Generate separately. Never print actual credentials in shared logs.

    docker compose --env-file .env.docker up -d --build --wait

Fresh migration runs once; known head rechecks the runtime role. API and worker run as retail_app, a non-superuser with app table DML and BYPASSRLS (server ownership checks still mandatory), no schema creation, temporary tables, version edits or truncate. The owner password is only supplied to postgres and migration. Changing existing volume passwords requires explicit operator review. Unexpected existing schema/revision stops; back up and review manually. Do not reset an existing volume. Open http://127.0.0.1:3000/ready then http://127.0.0.1:3000/. The build disables legacy preview routes and proxies /live-api/v1 to FastAPI. Only the live platform is served.

Explicit seed, using the tracked read-only synthetic snapshot and privately entered role passwords:
    docker compose --env-file .env.docker run --rm --no-deps -v "${PWD}/database/retail_connect.sqlite:/fixture/retail_connect.sqlite:ro" api python -m app.demo_seed --source /fixture/retail_connect.sqlite --apply --rebase

The import refuses nonempty data. Never use the CI-only verification module on operator databases. Optional worker profile: add --profile worker before up. Optional vision profile builds OCR worker only; model paths and read-only local weights need explicit configuration, no published vision port. Local speech/semantic/OSRM/Ollama remain separate operator setups, not included in the core container image.

Stop with docker compose --env-file .env.docker down (preserves data). Do not use down -v on an operator database. CI uses its own disposable project and deletes only its test volumes. This is local demo isolation, not a hardened production deployment.

CI evidence: run 46145168351 passed build/startup, synthetic seed, four role logins through Nginx, restricted-role negative permissions, repeated migration; final compose port assertion failed. A more direct binding inspection and full authenticated container order journey have been added; await successful run before treating overall Docker gate as green.

Full Docker workflow 46146611122 passed, including actual order journey and private host bindings. Windows parser passed; Windows operator runtime remains untested.
