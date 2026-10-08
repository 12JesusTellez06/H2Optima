@echo off
setlocal
cd /d "%~dp0"
title H2Optima - Habilitar acceso local

net session >nul 2>&1
if not "%errorlevel%"=="0" (
    echo Windows solicitara permiso de administrador.
    echo Presiona Si en la ventana de confirmacion.
    powershell.exe -NoProfile -Command "Start-Process -FilePath '%~f0' -Verb RunAs"
    exit /b
)

echo Configurando una regla local y restringida para H2Optima...
powershell.exe -NoProfile -ExecutionPolicy Bypass -File ".\scripts\enable_local_firewall.ps1"
if errorlevel 1 (
    echo.
    echo No fue posible crear la regla. Revisa el mensaje anterior.
) else (
    echo.
    echo Ahora cierra esta ventana y abre INICIAR_H2OPTIMA.cmd.
)
echo.
pause
