# Inicia H2Optima completo (7 contenedores) con Docker Compose.
# Uso: doble clic en INICIAR_H2OPTIMA.cmd  o  .\scripts\iniciar.ps1

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

Write-Host ""
Write-Host "==============================================" -ForegroundColor Cyan
Write-Host " H2Optima Jiquilpan - Microservicios" -ForegroundColor Cyan
Write-Host "==============================================" -ForegroundColor Cyan

# 1. Docker Desktop debe estar encendido
docker info *> $null
if ($LASTEXITCODE -ne 0) {
    Write-Host "Docker Desktop no esta iniciado. Abrelo, espera 'Engine running' y vuelve a ejecutar." -ForegroundColor Red
    exit 1
}

# 2. Archivo .env con secretos (se crea una sola vez)
function New-Secret([int]$length = 48) {
    $chars = (48..57) + (65..90) + (97..122)
    -join ($chars | Get-Random -Count $length | ForEach-Object { [char]$_ })
}

$envFile = Join-Path $root ".env"
$needsEnv = -not (Test-Path $envFile) -or -not (Select-String -Path $envFile -Pattern "^JWT_SECRET=" -Quiet)
if ($needsEnv) {
    if (Test-Path $envFile) {
        Copy-Item $envFile (Join-Path $root ".env.monolito") -Force
        Write-Host "Se respaldo el .env anterior como .env.monolito" -ForegroundColor Yellow
    }
    $content = Get-Content (Join-Path $root ".env.example") -Raw
    $content = $content -replace "POSTGRES_PASSWORD=.*", "POSTGRES_PASSWORD=$(New-Secret 24)"
    $content = $content -replace "DJANGO_SECRET_KEY=.*", "DJANGO_SECRET_KEY=$(New-Secret 50)"
    $content = $content -replace "JWT_SECRET=.*", "JWT_SECRET=$(New-Secret 50)"
    Set-Content -Path $envFile -Value $content -Encoding UTF8
    Write-Host "Se creo .env con contrasenas aleatorias." -ForegroundColor Green
}

# 3. Construir e iniciar los contenedores
Write-Host "Construyendo e iniciando los microservicios (la primera vez tarda varios minutos)..."
docker compose up -d --build --remove-orphans
if ($LASTEXITCODE -ne 0) {
    Write-Host "Docker Compose fallo. Revisa el mensaje anterior." -ForegroundColor Red
    exit 1
}

# 4. Esperar a que el gateway responda
$port = (Select-String -Path $envFile -Pattern "^H2O_PUERTO=(\d+)").Matches.Groups[1].Value
if (-not $port) { $port = "8080" }
$url = "http://localhost:$port/"
Write-Host "Esperando a que todos los servicios esten saludables..."
$ready = $false
for ($i = 0; $i -lt 90; $i++) {
    try {
        $response = Invoke-WebRequest -Uri "$($url)gateway/health" -UseBasicParsing -TimeoutSec 3
        if ($response.StatusCode -eq 200) { $ready = $true; break }
    } catch { }
    Start-Sleep -Seconds 2
}

docker compose ps
if (-not $ready) {
    Write-Host "El gateway todavia no responde. Revisa: docker compose logs --tail 50" -ForegroundColor Red
    exit 1
}

Write-Host ""
Write-Host "H2Optima esta listo en $url" -ForegroundColor Green
Write-Host "Documentacion de la API de IA: $($url)api/ia/docs"
Write-Host "Para detenerlo: DETENER_H2OPTIMA.cmd"
Start-Process $url
