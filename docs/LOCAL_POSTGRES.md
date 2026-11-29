# Local PostgreSQL setup (pending verification)

## Existing Windows and WSL development environment

Run these in three PowerShell windows from `D:\final_year_project`. The existing WSL cluster is PostgreSQL 17 on port 5432.

1. Check it with `wsl -d Ubuntu-24.04 -u root -- pg_isready -p 5432`. If it is stopped, run `wsl -d Ubuntu-24.04 -u root -- pg_ctlcluster 17 main start`.
2. Start FastAPI with `powershell.exe -ExecutionPolicy Bypass -File .\scripts\windows\start-local-api.ps1`. It requires a loopback database URL and JWT secret in `services/api/.env.local`. If readiness fails while `pg_isready` succeeds inside WSL, check that Windows can reach PostgreSQL on the configured loopback port.
3. Run `npm.cmd run dev:live -- --port 5173 --strictPort` and open [the live app](http://127.0.0.1:5173). [API readiness](http://127.0.0.1:8000/ready) should report `0019_role_signup_approval`.

No Docker CLI, PostgreSQL CLI, PostgreSQL service or Docker service was found in PATH or the standard locations checked on this machine. C:\Program Files\Docker exists but contains no docker.exe. The existing migration requires PostgreSQL 16 with pgvector, uuid-ossp, pgcrypto and pg_trgm; PostGIS is optional in the current SQL but required for planned geospatial features. No server or migration has been verified.

A free option is Docker Desktop with its WSL 2 backend and Compose, subject to Docker Desktop licensing terms. Install Docker Desktop and WSL 2 as appropriate for this machine; configure the Docker/WSL virtual disk location on D: before pulling images, and ensure there is enough D: space. Some Windows components may still require space on C:. Alternatively install PostgreSQL 16 with a data directory on D:, then install compatible pgvector and PostGIS extensions. Both paths need working extension binaries; PostgreSQL alone is not sufficient.

For a disposable Docker database, configure Docker storage on D:, copy .env.example to .env, run `docker compose config`, then `docker compose up -d postgres`, `docker compose up -d api`, and `docker compose exec api alembic upgrade head`. The existing compose image includes pgvector but may not include PostGIS; verify extension availability and schema operations. Existing PostgreSQL volumes may already contain schema and need inspection before migrations. Do not delete or reuse data volumes blindly. Docker setup, disk relocation and these commands have not been tested here.

## Native Windows setup (free, not yet tested here)

1. Download the PostgreSQL 16 Windows installer from https://www.postgresql.org/download/windows/. During installation choose `D:\PostgreSQL\16` for program files and `D:\PostgreSQL\data16` as the data directory; set a strong local administrator password and retain port 5432. The installer includes Stack Builder. Existing instances/data must be inspected, not replaced.
2. Launch Stack Builder for this PostgreSQL 16 installation and select Spatial Extensions > PostGIS for the same major version. See https://www.postgis.net/documentation/getting_started/install_windows/.
3. Install the free Visual Studio C++ build tools. Open an elevated **x64 Native Tools Command Prompt**, and build the pgvector release using the same PostgreSQL installation (see https://github.com/pgvector/pgvector#installation---windows):

```cmd
set "PGROOT=D:\PostgreSQL\16"
set "TEMP=D:\dev-cache\temp"
set "TMP=D:\dev-cache\temp"
cd /d D:\dev-cache
git clone --branch v0.8.7 https://github.com/pgvector/pgvector.git pgvector-0.8.7
cd pgvector-0.8.7
nmake /F Makefile.win
nmake /F Makefile.win install
```

4. In PowerShell, use `D:\PostgreSQL\16\bin\createdb.exe -U postgres retail_connect_dev`, then use `D:\PostgreSQL\16\bin\psql.exe -U postgres -d retail_connect_dev` and run `CREATE EXTENSION vector; CREATE EXTENSION postgis;`. PostgreSQL will prompt for the password. Confirm the database is new and disposable. Do not place passwords in committed files or shell history.
5. Configure `DATABASE_URL` for the local database using an uncommitted environment file or temporary environment variable (URL-encode special password characters). From `D:\final_year_project\services\api`, run `..\..\.venv\Scripts\alembic.exe upgrade head`. Run this only on a fresh or reviewed database; do not stamp or overwrite an existing schema blindly. Confirm extensions and tables before claiming migrations pass.

These instructions are based on the upstream documentation but were not executed on this machine. Some installer or Windows components may use C: even when PostgreSQL, data, build source and temp paths are on D:.
