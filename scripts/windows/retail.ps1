param(
    [ValidateSet('Setup','Check','Upgrade','Seed','Api','Web','Worker','VisionSetup','Vision','Health','Accept','Validate')]
    [string]$Action = 'Check',
    [string]$CacheRoot = 'D:\dev-cache',
    [string]$ApiVenv = '',
    [string]$VisionVenv = '',
    [switch]$Rebase
)
$ErrorActionPreference = 'Stop'
$Root = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
if (-not $ApiVenv) { $ApiVenv = Join-Path $Root '.venv' }
if (-not $VisionVenv) { $VisionVenv = Join-Path $CacheRoot 'venv-vision' }
$ApiPython = Join-Path $ApiVenv 'Scripts\python.exe'
$VisionPython = Join-Path $VisionVenv 'Scripts\python.exe'
$Api = Join-Path $Root 'services\api'
$Vision = Join-Path $Root 'services\vision'
foreach ($dir in @('temp','pip','npm','bun','huggingface','torch','models','ollama')) {
    New-Item -ItemType Directory -Force (Join-Path $CacheRoot $dir) | Out-Null
}
$env:TEMP = Join-Path $CacheRoot 'temp'
$env:TMP = $env:TEMP
$env:PIP_CACHE_DIR = Join-Path $CacheRoot 'pip'
$env:npm_config_cache = Join-Path $CacheRoot 'npm'
$env:BUN_INSTALL_CACHE_DIR = Join-Path $CacheRoot 'bun'
$env:HF_HOME = Join-Path $CacheRoot 'huggingface'
$env:TORCH_HOME = Join-Path $CacheRoot 'torch'
$env:OLLAMA_MODELS = Join-Path $CacheRoot 'ollama'
function Invoke-Checked {
    param([string]$Exe,[string[]]$Arguments)
    & $Exe @Arguments
    if ($LASTEXITCODE -ne 0) { throw "Command failed ($LASTEXITCODE): $Exe" }
}
function Require-Api {
    if (-not (Test-Path $ApiPython)) { throw 'Run Setup or supply -ApiVenv for the existing environment.' }
    if (-not (Test-Path (Join-Path $Api '.env'))) { throw 'Create services/api/.env privately from services/api/env.local.example first.' }
}
Push-Location $Root
try {
    switch ($Action) {
        'Setup' {
            if (-not (Get-Command node -ErrorAction SilentlyContinue)) { throw 'Install Node.js 22+.' }
            if (-not (Get-Command bun -ErrorAction SilentlyContinue)) { throw 'Install Bun; the repository uses its frozen lockfile.' }
            if (-not (Test-Path $ApiPython)) {
                Invoke-Checked 'py' @('-3.12','-m','venv',$ApiVenv)
            }
            Invoke-Checked $ApiPython @('-m','pip','install','-r',(Join-Path $Api 'requirements.txt'),'-r',(Join-Path $Root 'ml\forecasting\requirements.txt'))
            Invoke-Checked 'bun' @('install','--frozen-lockfile')
            Write-Host 'Dependencies installed. Preserve your existing private services/api/.env; see docs/FINAL_DEMO.md.'
        }
        'Check' { Require-Api; Set-Location $Api; Invoke-Checked $ApiPython @('-m','app.deploy') }
        'Upgrade' { Require-Api; Set-Location $Api; Invoke-Checked $ApiPython @('-m','app.deploy','--upgrade') }
        'Seed' {
            Require-Api; Set-Location $Api
            Invoke-Checked $ApiPython @('-m','app.deploy','--require-head')
            Invoke-Checked $ApiPython @('-m','app.demo_seed')
            $argsSeed = @('-m','app.demo_seed','--apply')
            if ($Rebase) { $argsSeed += '--rebase' }
            Invoke-Checked $ApiPython $argsSeed
        }
        'Api' {
            Require-Api; Set-Location $Api
            Invoke-Checked $ApiPython @('-m','app.deploy','--require-head')
            Invoke-Checked $ApiPython @('-m','uvicorn','app.main:app','--host','127.0.0.1','--port','8000','--no-access-log')
        }
        'Web' { Invoke-Checked 'npm.cmd' @('run','dev:live','--','--port','5173','--strictPort') }
        'Worker' {
            Require-Api; Set-Location $Api
            Invoke-Checked $ApiPython @('-m','app.deploy','--require-head')
            Invoke-Checked $ApiPython @('-m','app.agents.proactive_worker','--watch','--interval','60','--limit','25')
        }
        'VisionSetup' {
            if (-not (Test-Path $VisionPython)) { Invoke-Checked 'py' @('-3.12','-m','venv',$VisionVenv) }
            Invoke-Checked $VisionPython @('-m','pip','install','-r',(Join-Path $Vision 'requirements-onnx.txt'))
        }
        'Vision' {
            if (-not (Test-Path $VisionPython)) { throw 'Run VisionSetup or supply -VisionVenv.' }
            Set-Location $Vision
            Invoke-Checked $VisionPython @('-m','uvicorn','main:app','--host','127.0.0.1','--port','8001','--no-access-log')
        }
        'Health' {
            $health = Invoke-RestMethod 'http://127.0.0.1:8000/health' -TimeoutSec 10
            if (-not $health.database_connected) { throw 'Backend database not connected.' }
            $health | ConvertTo-Json
            try { Invoke-RestMethod 'http://127.0.0.1:8001/health' -TimeoutSec 5 | ConvertTo-Json } catch { Write-Host 'Optional vision service unavailable.' }
            $web = Invoke-WebRequest 'http://127.0.0.1:5173/' -UseBasicParsing -TimeoutSec 10
            Write-Host "Frontend HTTP $($web.StatusCode)"
        }
        'Accept' {
            Require-Api; Set-Location $Api
            Invoke-Checked $ApiPython @('-m','app.release_check','--mode','windows')
        }
        'Validate' {
            Require-Api
            Invoke-Checked 'npm.cmd' @('run','lint')
            Invoke-Checked 'npm.cmd' @('run','build')
            Invoke-Checked 'npm.cmd' @('test')
            Set-Location $Api
            # Never run database integration tests against the hosted configured database.
            $env:RUN_LOCAL_DB_INTEGRATION = '0'
            Invoke-Checked $ApiPython @('-m','pytest','-q','tests')
        }
    }
} finally { Pop-Location }
