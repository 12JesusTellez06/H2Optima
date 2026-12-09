@echo off
REM Detiene todos los contenedores de H2Optima y cierra sus ventanas de registros.
REM Los datos se conservan en los volumenes de Docker.
title Deteniendo H2Optima
cd /d "%~dp0"
docker compose down
taskkill /f /fi "WINDOWTITLE eq H2Optima - *" >nul 2>&1
echo.
echo H2Optima se detuvo. Los datos siguen guardados en Docker.
pause
