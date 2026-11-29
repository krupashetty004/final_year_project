$ErrorActionPreference = 'Stop'
$project = Resolve-Path (Join-Path $PSScriptRoot '../..')
Set-Location (Join-Path $project 'services/api')
$python = Join-Path $project '.venv/Scripts/python.exe'
if (!(Test-Path -LiteralPath '.env.local') -or !(Test-Path -LiteralPath $python)) {
    throw 'Local startup requires services/api/.env.local and the project .venv.'
}
# Load the explicit local configuration before importing any application code.
# A stale process-level URL must not redirect this command to the hosted database.
@'
import os
from urllib.parse import urlsplit

from dotenv import dotenv_values

config = dotenv_values(".env.local", interpolate=False)
url = config.get("DATABASE_URL") or ""
if urlsplit(url).hostname not in {"localhost", "127.0.0.1", "::1"}:
    raise SystemExit("Local API startup requires a loopback DATABASE_URL in .env.local")
if not config.get("JWT_SECRET"):
    raise SystemExit("Configure JWT_SECRET in .env.local")
os.environ.update({key: value for key, value in config.items() if value is not None})
os.environ["RETAIL_API_ENV_FILE"] = ".env.local"
os.environ.setdefault("PGCONNECT_TIMEOUT", "5")

import uvicorn

uvicorn.run("app.main:app", host="127.0.0.1", port=8000)
'@ | & $python -B -
exit $LASTEXITCODE
