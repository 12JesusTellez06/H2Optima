@echo off
chcp 65001 >nul
title H2Optima - Subir a GitHub
cd /d "%~dp0"
for /f "delims=" %%b in ('git rev-parse --abbrev-ref HEAD') do set "RAMA=%%b"
echo.
echo  Subiendo la rama %RAMA% a GitHub...
echo.
git status --short
git push -u origin %RAMA%
if errorlevel 1 (
  echo.
  echo  No se pudo subir. Revisa tu internet o inicia sesion en GitHub y vuelve a intentarlo.
) else (
  echo.
  echo  Listo. Tus cambios estan en:
  echo  https://github.com/12JesusTellez06/H2Optima/tree/%RAMA%
)
echo.
pause
