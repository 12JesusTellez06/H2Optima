param(
    [Parameter(Mandatory = $true)]
    [string]$GitName,

    [Parameter(Mandatory = $true)]
    [string]$GitEmail
)

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
Set-Location $ProjectRoot

git config user.name $GitName
git config user.email $GitEmail
git add .
git commit -m "chore: initialize H2Optima project structure"

Write-Host "Primer commit creado en la rama main."

