# Abre TODO H2Optima con un solo doble clic (INICIAR_H2OPTIMA.cmd):
#   1. Enciende Docker Desktop si esta apagado y espera el motor.
#   2. Crea/completa .env con claves aleatorias.
#   3. Construye e inicia los 9 contenedores (docker compose).
#   4. Espera a que todos los servicios esten saludables.
#   5. Abre una ventana de registros por cada microservicio.
#   6. Abre el navegador (portal, panel de WhatsApp y API de IA) y VS Code.
#
# Opciones: .\scripts\iniciar.ps1 -SinRegistros -SinNavegador -SinVSCode

param(
    [switch]$SinRegistros,
    [switch]$SinNavegador,
    [switch]$SinVSCode
)

$ErrorActionPreference = "Continue"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

function Write-Step([string]$text) { Write-Host ""; Write-Host ">> $text" -ForegroundColor Cyan }
function Write-Ok([string]$text) { Write-Host "   $text" -ForegroundColor Green }
function Write-Fail([string]$text) { Write-Host "   $text" -ForegroundColor Red }

function Test-Docker {
    cmd /c "docker info >nul 2>&1"
    return ($LASTEXITCODE -eq 0)
}

function New-Secret([int]$length = 48) {
    $chars = (48..57) + (65..90) + (97..122)
    -join (1..$length | ForEach-Object { [char]($chars | Get-Random) })
}

Write-Host ""
Write-Host "==============================================" -ForegroundColor Cyan
Write-Host "  H2Optima Jiquilpan - Microservicios" -ForegroundColor Cyan
Write-Host "==============================================" -ForegroundColor Cyan

# 1. Docker Desktop ---------------------------------------------------------
Write-Step "Docker Desktop"
if (-not (Test-Docker)) {
    $dockerExe = Join-Path $env:ProgramFiles "Docker\Docker\Docker Desktop.exe"
    if (Test-Path $dockerExe) {
        Write-Host "   Abriendo Docker Desktop..."
        Start-Process $dockerExe
    } else {
        Write-Fail "No se encontro Docker Desktop. Abrelo manualmente."
    }
    Write-Host "   Esperando a que el motor diga 'Engine running' (hasta 3 minutos)..."
    for ($i = 0; $i -lt 90 -and -not (Test-Docker); $i++) { Start-Sleep -Seconds 2 }
    if (-not (Test-Docker)) {
        Write-Fail "Docker no respondio. Abre Docker Desktop, espera 'Engine running' y vuelve a intentar."
        exit 1
    }
}
Write-Ok "Motor de Docker listo."

# 2. Archivo .env -------------------------------------------------------------
Write-Step "Configuracion (.env)"
$envFile = Join-Path $root ".env"
$needsEnv = (-not (Test-Path $envFile)) -or (-not (Select-String -Path $envFile -Pattern "^JWT_SECRET=" -Quiet))
if ($needsEnv) {
    if (Test-Path $envFile) {
        Copy-Item $envFile (Join-Path $root ".env.monolito") -Force
        Write-Host "   Se respaldo el .env anterior como .env.monolito" -ForegroundColor Yellow
    }
    $content = Get-Content (Join-Path $root ".env.example") -Raw
    $content = $content -replace "(?m)^POSTGRES_PASSWORD=.*$", "POSTGRES_PASSWORD=$(New-Secret 24)"
    $content = $content -replace "(?m)^DJANGO_SECRET_KEY=.*$", "DJANGO_SECRET_KEY=$(New-Secret 50)"
    $content = $content -replace "(?m)^JWT_SECRET=.*$", "JWT_SECRET=$(New-Secret 50)"
    $content = $content -replace "(?m)^WAHA_API_KEY=.*$", "WAHA_API_KEY=$(New-Secret 32)"
    $content = $content -replace "(?m)^WAHA_DASHBOARD_PASSWORD=.*$", "WAHA_DASHBOARD_PASSWORD=$(New-Secret 24)"
    [System.IO.File]::WriteAllText($envFile, $content)
    Write-Ok "Se creo .env con contrasenas aleatorias."
}
if (-not (Select-String -Path $envFile -Pattern "^WAHA_API_KEY=" -Quiet)) {
    Add-Content -Path $envFile -Value "`nWAHA_API_KEY=$(New-Secret 32)`nWAHA_DASHBOARD_PASSWORD=$(New-Secret 24)`nWAHA_PUERTO=3001`nNOTIF_MODO=waha"
    Write-Ok "Se agregaron las claves de WhatsApp (WAHA)."
}
Write-Ok ".env listo."

# 3. Contenedores --------------------------------------------------------------
Write-Step "Construyendo e iniciando los 9 contenedores (la primera vez tarda varios minutos)"
docker compose up -d --build --remove-orphans
if ($LASTEXITCODE -ne 0) {
    Write-Fail "Docker Compose fallo. Revisa el mensaje anterior."
    exit 1
}

# 4. Esperar a que todo responda ------------------------------------------------
Write-Step "Esperando a que todos los servicios esten saludables"
$port = "8080"
$portLine = Select-String -Path $envFile -Pattern "^H2O_PUERTO=(\d+)"
if ($portLine) { $port = $portLine.Matches[0].Groups[1].Value }
$url = "http://localhost:$port"
$urlOperador = "http://127.0.0.1:$port"
$ready = $false
for ($i = 0; $i -lt 120; $i++) {
    try {
        $response = Invoke-WebRequest -Uri "$url/gateway/health" -UseBasicParsing -TimeoutSec 3
        if ($response.StatusCode -eq 200) { $ready = $true; break }
    } catch { }
    Write-Host -NoNewline "."
    Start-Sleep -Seconds 2
}
Write-Host ""
docker compose ps --format "table {{.Service}}\t{{.Status}}"
if (-not $ready) {
    Write-Fail "El gateway todavia no responde. Revisa las ventanas de registros o: docker compose logs --tail 50"
}

# 5. Una ventana de registros por microservicio ----------------------------------
if (-not $SinRegistros) {
    Write-Step "Abriendo ventanas de registros"
    $services = @("ms-usuarios", "ms-zonas", "ms-pronosticos", "ms-ia", "ms-notificaciones", "web")
    foreach ($service in $services) {
        Start-Process cmd.exe -WorkingDirectory $root -ArgumentList "/k", "title H2Optima - $service & docker compose logs -f --tail 40 $service"
        Write-Ok "Ventana: $service"
    }
    Write-Host "   Cerrar estas ventanas NO apaga los servicios (siguen en Docker)."
}

# 6. Navegador y VS Code ----------------------------------------------------------
if ($ready -and -not $SinNavegador) {
    Write-Step "Abriendo el navegador"
    # Cada direccion guarda su propia sesion: operador y jefe no se pisan.
    Start-Process "$urlOperador/cuenta/acceso/"
    Start-Process "$url/cuenta/jefatura/whatsapp/"
    Start-Process "$url/api/ia/docs"
    Write-Ok "Operador: $urlOperador  |  Jefe: $url  |  Documentacion de la IA."
}
if (-not $SinVSCode -and (Get-Command code -ErrorAction SilentlyContinue)) {
    Write-Step "Abriendo Visual Studio Code"
    & code "$root"
}

Write-Host ""
Write-Host "==============================================" -ForegroundColor Green
if ($ready) {
    Write-Host "  H2Optima esta listo en $url/" -ForegroundColor Green
} else {
    Write-Host "  H2Optima se inicio con advertencias (revisa los registros)" -ForegroundColor Yellow
}
Write-Host "  Operador:   $urlOperador/  (trabajadores)"
Write-Host "  Jefe:       $url/  (jefatura)"
Write-Host "  Usa una direccion para cada cuenta y no se cambian entre pestanas."
Write-Host "  API de IA:  $url/api/ia/docs"
Write-Host "  WhatsApp:   Jefatura > WhatsApp (escanea el QR)"
Write-Host "  pgAdmin:    localhost:5434 (usuario y clave en .env)"
Write-Host "  Detener:    DETENER_H2OPTIMA.cmd"
Write-Host "==============================================" -ForegroundColor Green
