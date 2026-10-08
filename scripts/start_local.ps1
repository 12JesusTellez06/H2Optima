param(
    [int]$Port = 8080,
    [switch]$NoBrowser
)

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
$WindowsVenvPython = Join-Path $ProjectRoot ".venv-windows\Scripts\python.exe"
$DefaultVenvPython = Join-Path $ProjectRoot ".venv\Scripts\python.exe"
$PythonExecutable = if (Test-Path -LiteralPath $WindowsVenvPython) {
    $WindowsVenvPython
} else {
    $DefaultVenvPython
}
$ManagePy = Join-Path $ProjectRoot "backend\manage.py"
$BindAddress = "127.0.0.1"
$BaseUrl = "http://${BindAddress}:$Port"
$AccessUrl = "$BaseUrl/cuenta/acceso/"

Set-Location $ProjectRoot

if (-not (Test-Path -LiteralPath $PythonExecutable)) {
    throw "No existe .venv. Ejecuta primero .\scripts\setup.ps1."
}

if (-not (Test-Path -LiteralPath (Join-Path $ProjectRoot ".env"))) {
    throw "No existe .env. Ejecuta primero .\scripts\setup.ps1."
}

try {
    $healthCode = & curl.exe --silent --output NUL --write-out "%{http_code}" --max-time 2 --noproxy "*" "$BaseUrl/api/v1/health/"
    if ($LASTEXITCODE -eq 0 -and $healthCode -eq "200") {
        Write-Host "H2Optima ya esta ejecutandose en $BaseUrl"
        if (-not $NoBrowser) {
            Start-Process $AccessUrl
        }
        exit 0
    }
} catch {
    # El servidor no esta activo; se iniciara a continuacion.
}

Write-Host "Comprobando PostgreSQL y migraciones..."
& $PythonExecutable $ManagePy migrate --noinput --no-color
if ($LASTEXITCODE -ne 0) {
    throw "No fue posible preparar la base de datos. Revisa PostgreSQL en localhost:5433."
}

Write-Host "Iniciando H2Optima en $AccessUrl"
Write-Host "Para detener el servidor presiona Ctrl+C."

$BrowserJob = $null
if (-not $NoBrowser) {
    $BrowserJob = Start-Job -ScriptBlock {
        param($Url)
        Start-Sleep -Seconds 2
        Start-Process $Url
    } -ArgumentList $AccessUrl
}

try {
    & $PythonExecutable -u $ManagePy runserver "${BindAddress}:$Port" --noreload --no-color
} finally {
    if ($null -ne $BrowserJob) {
        Remove-Job -Job $BrowserJob -Force -ErrorAction SilentlyContinue
    }
}
