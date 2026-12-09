# Muestra las cuentas para entrar a H2Optima y probarlo.
#   1. Copia los usuarios y pronosticos de la version anterior (PostgreSQL 18, puerto 5433).
#   2. Lista cada cuenta con su correo y la contrasena que genera el sistema.
#   3. Permite poner una contrasena nueva al jefe si no la recuerdas.
# Uso: doble clic en USUARIOS_DE_PRUEBA.cmd (con H2Optima ya iniciado).

$ErrorActionPreference = "Continue"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

function Write-Step([string]$text) { Write-Host ""; Write-Host ">> $text" -ForegroundColor Cyan }

Write-Host ""
Write-Host "==============================================" -ForegroundColor Cyan
Write-Host "  H2Optima - Cuentas para probar" -ForegroundColor Cyan
Write-Host "==============================================" -ForegroundColor Cyan

cmd /c "docker compose exec -T ms-usuarios python -c 0 >nul 2>&1"
if ($LASTEXITCODE -ne 0) {
    Write-Host "H2Optima no esta encendido. Ejecuta primero INICIAR_H2OPTIMA.cmd" -ForegroundColor Red
    exit 1
}

# 1. Actualizar ms-usuarios con el comando que muestra las contrasenas iniciales
Write-Step "Actualizando ms-usuarios"
docker compose up -d --build ms-usuarios
Write-Host "   Esperando a que ms-usuarios responda..."
for ($i = 0; $i -lt 40; $i++) {
    cmd /c "docker compose exec -T ms-usuarios python manage.py check >nul 2>&1"
    if ($LASTEXITCODE -eq 0) { break }
    Start-Sleep -Seconds 2
}

# 2. Migrar datos de la version anterior
Write-Step "Copiando usuarios y pronosticos de la version anterior (PostgreSQL 18)"
$python = Join-Path $root ".venv-windows\Scripts\python.exe"
if (-not (Test-Path $python)) { $python = "python" }
if (Test-Path (Join-Path $root ".env.monolito")) {
    & $python (Join-Path $root "scripts\migrar_datos_monolito.py")
    if ($LASTEXITCODE -ne 0) {
        Write-Host "   No se pudo leer la base anterior. Revisa que el servicio postgresql-x64-18 este iniciado." -ForegroundColor Yellow
    }
} else {
    Write-Host "   No existe .env.monolito: no hay base anterior que copiar." -ForegroundColor Yellow
}

# 3. Listar cuentas
Write-Step "Cuentas registradas"
docker compose exec -T ms-usuarios python manage.py list_h2optima_users --contrasena-inicial

$bosses = docker compose exec -T ms-usuarios python manage.py shell -c "from django.contrib.auth import get_user_model as g; print(','.join(g().objects.filter(is_staff=True).values_list('username', flat=True)))"
$bosses = "$($bosses | Select-Object -Last 1)".Trim()

Write-Host ""
Write-Host "  Trabajador: entra con el selector TRABAJADOR, su correo y la contrasena de la tabla." -ForegroundColor Green
Write-Host "  Jefe:       entra con el selector JEFE y la contrasena que escribiste al crearlo." -ForegroundColor Green

# 4. Jefe: crear uno o cambiar su contrasena
if (-not $bosses) {
    Write-Step "No hay ninguna cuenta de jefe"
    $email = Read-Host "Correo del jefe (Enter = jefe@jiquilpan.gob.mx)"
    if (-not $email) { $email = "jefe@jiquilpan.gob.mx" }
    docker compose exec ms-usuarios python manage.py create_h2optima_boss --email $email
} else {
    Write-Host ""
    $answer = Read-Host "No recuerdas la contrasena del jefe ($bosses)? Escribe S para poner una nueva, o Enter para terminar"
    if ($answer -match "^[sS]") {
        $email = ($bosses -split ",")[0]
        docker compose exec ms-usuarios python manage.py changepassword $email
    }
}

Write-Host ""
Write-Host "Abre http://localhost:8080/ para entrar." -ForegroundColor Green
