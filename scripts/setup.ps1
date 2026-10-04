param(
    [switch]$SkipSeed
)

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
Set-Location $ProjectRoot

if (-not (Test-Path ".env")) {
    Copy-Item ".env.example" ".env"
    Write-Host "Se creo .env. Cambia los secretos antes de ejecutar el proyecto."
}

docker compose up -d db

$DatabaseReady = $false
for ($Attempt = 1; $Attempt -le 24; $Attempt++) {
    $ContainerId = docker compose ps -q db
    $Health = if ($ContainerId) {
        docker inspect --format "{{.State.Health.Status}}" $ContainerId 2>$null
    }
    if ($Health -eq "healthy") {
        $DatabaseReady = $true
        break
    }
    Start-Sleep -Seconds 2
}

if (-not $DatabaseReady) {
    throw "PostgreSQL no estuvo disponible dentro del tiempo esperado. Revisa Docker Desktop."
}

$PythonExecutable = Join-Path $ProjectRoot ".venv\Scripts\python.exe"
if (-not (Test-Path -LiteralPath $PythonExecutable)) {
    throw "No existe .venv. Crea el entorno e instala requirements\dev.txt antes de continuar."
}

& $PythonExecutable backend\manage.py migrate
if (-not $SkipSeed) {
    & $PythonExecutable backend\manage.py seed_jiquilpan
}

Write-Host "PostgreSQL/PostGIS esta listo en Docker y Django ya tiene sus migraciones."

