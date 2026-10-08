@echo off
cd /d "%~dp0"
powershell.exe -NoProfile -ExecutionPolicy Bypass -File ".\scripts\start_local.ps1"
if errorlevel 1 (
    echo.
    echo H2Optima no pudo iniciar. Revisa el mensaje mostrado arriba.
    pause
)
