param(
    [string]$RemoteUrl = "https://github.com/12JesusTellez06/H2Optima.git"
)

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
Set-Location $ProjectRoot

if (-not (Test-Path -LiteralPath ".git")) {
    git init -b main
}

$OriginExists = git remote 2>$null | Select-String -SimpleMatch "origin"
if ($OriginExists) {
    git remote set-url origin $RemoteUrl
} else {
    git remote add origin $RemoteUrl
}

git fetch origin
if ($LASTEXITCODE -ne 0) {
    throw "No fue posible descargar el historial de GitHub. Revisa tu sesión de Git."
}

# Sin --hard: actualiza el historial y el índice sin sobrescribir archivos locales.
git reset --mixed origin/main
git branch --set-upstream-to=origin/main main

Write-Host "H2Optima quedó enlazado con origin/main. No se sobrescribieron archivos locales."
git status --short --branch
