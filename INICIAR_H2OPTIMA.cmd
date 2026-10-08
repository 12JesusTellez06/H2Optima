@echo off
setlocal
cd /d "%~dp0"
title H2Optima - Servidor local
echo ================================================
echo       H2Optima Jiquilpan - Inicio local
echo ================================================
echo.

set "H2OPTIMA_PYTHON=.\.venv-windows\Scripts\python.exe"
if not exist "%H2OPTIMA_PYTHON%" set "H2OPTIMA_PYTHON=.\.venv\Scripts\python.exe"

if not exist "%H2OPTIMA_PYTHON%" (
    echo ERROR: No se encontro un entorno virtual de Python.
    echo Ejecuta primero el archivo scripts\setup.ps1.
    pause
    exit /b 1
)

"%H2OPTIMA_PYTHON%" -u ".\scripts\start_local.py"
if errorlevel 1 (
    echo.
    echo H2Optima no pudo iniciar. Revisa el mensaje mostrado arriba.
    pause
)
