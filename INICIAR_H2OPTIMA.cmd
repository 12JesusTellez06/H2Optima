@echo off
REM Abre TODO H2Optima con un doble clic: Docker, los 9 contenedores,
REM una ventana de registros por microservicio, el navegador y VS Code.
title Iniciando H2Optima
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\iniciar.ps1" %*
echo.
pause
