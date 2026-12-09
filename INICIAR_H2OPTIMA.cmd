@echo off
REM Inicia H2Optima (todos los microservicios) con Docker Desktop.
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\iniciar.ps1"
echo.
pause
