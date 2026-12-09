@echo off
REM Muestra las cuentas para entrar a H2Optima (trae tambien los usuarios de la version anterior).
title Cuentas de H2Optima
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\usuarios_de_prueba.ps1"
echo.
pause
