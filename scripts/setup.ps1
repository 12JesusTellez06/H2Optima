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

$PythonExecutable = Join-Path $ProjectRoot ".venv\Scripts\python.exe"
if (-not (Test-Path -LiteralPath $PythonExecutable)) {
    throw "No existe .venv. Crea el entorno e instala requirements\dev.txt antes de continuar."
}

& $PythonExecutable backend\manage.py migrate
if (-not $SkipSeed) {
    & $PythonExecutable backend\manage.py seed_jiquilpan
}

Write-Host "PostgreSQL local esta disponible y Django ya tiene sus migraciones."

