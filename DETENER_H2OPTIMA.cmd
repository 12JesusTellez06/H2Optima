@echo off
REM Detiene todos los contenedores de H2Optima. Los datos se conservan.
cd /d "%~dp0"
docker compose down
echo.
echo H2Optima se detuvo. Los datos siguen guardados en el volumen h2optima_ms_pgdata.
pause
