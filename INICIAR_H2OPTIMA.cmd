@echo off
setlocal
cd /d "%~dp0"
title H2Optima - Servidor local
echo ================================================
echo       H2Optima Jiquilpan - Inicio local
echo ================================================
echo.

if not exist ".\.venv\Scripts\python.exe" (
    echo ERROR: No se encontro el entorno virtual .venv.
    echo Ejecuta primero el archivo scripts\setup.ps1.
    pause
    exit /b 1
)

".\.venv\Scripts\python.exe" -u ".\scripts\start_local.py"
if errorlevel 1 (
    echo.
    echo H2Optima no pudo iniciar. Revisa el mensaje mostrado arriba.
    pause
)
