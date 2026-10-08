$ErrorActionPreference = "Stop"

$ruleName = "H2Optima Django local"
$projectRoot = Split-Path -Parent $PSScriptRoot
$pythonPath = Join-Path $projectRoot ".venv-windows\Scripts\python.exe"

if (-not (Test-Path -LiteralPath $pythonPath)) {
    throw "No se encontro el ejecutable de H2Optima: $pythonPath"
}

$existingRule = Get-NetFirewallRule -DisplayName $ruleName -ErrorAction SilentlyContinue
if ($null -ne $existingRule) {
    $existingRule | Remove-NetFirewallRule
}

New-NetFirewallRule `
    -DisplayName $ruleName `
    -Description "Permite exclusivamente el servidor local de desarrollo de H2Optima." `
    -Direction Inbound `
    -Action Allow `
    -Program $pythonPath `
    -Protocol TCP `
    -LocalAddress 127.0.0.1 `
    -RemoteAddress 127.0.0.1 `
    -LocalPort 8080 `
    -Profile Any `
    -EdgeTraversalPolicy Block | Out-Null

Write-Host ""
Write-Host "Acceso local de H2Optima habilitado correctamente." -ForegroundColor Green
Write-Host "La regla solo permite 127.0.0.1 en el puerto 8080."
