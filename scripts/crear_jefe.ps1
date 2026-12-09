# Crea la cuenta del jefe dentro del microservicio ms-usuarios.
# Uso: .\scripts\crear_jefe.ps1 -Email jefe@jiquilpan.gob.mx -Nombre "Jose de Jesus" -Apellidos "Tellez Olloqui"

param(
    [Parameter(Mandatory = $true)][string]$Email,
    [string]$Nombre = "",
    [string]$Apellidos = ""
)

Set-Location (Split-Path -Parent $PSScriptRoot)
docker compose exec ms-usuarios python manage.py create_h2optima_boss `
    --email $Email --first-name $Nombre --last-name $Apellidos
