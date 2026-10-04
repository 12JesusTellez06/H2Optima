# Guía de colaboración

Esta guía mantiene el historial de H2Optima ordenado y permite identificar con
claridad el trabajo de cada integrante.

## Antes de comenzar

1. Actualiza la rama principal con `git pull origin main`.
2. Crea una rama desde `main`.
3. Relaciona el cambio con una actividad de Jira cuando corresponda.

Nombres recomendados:

- `feature/pronostico-zona`
- `fix/validacion-fecha`
- `docs/actualiza-readme`
- `test/api-predicciones`

## Commits

Usa mensajes breves en presente:

- `feat: agrega filtro de historial por zona`
- `fix: corrige validación del nivel de tanque`
- `docs: explica instalación con Docker`
- `test: cubre el modo manual de predicción`
- `chore: actualiza dependencias de desarrollo`

No agregues `.env`, contraseñas, tokens, `.venv`, bases locales, cachés ni
archivos generados por el editor.

## Verificación obligatoria

Con PostgreSQL activo en Docker:

```powershell
docker compose up -d db
.\.venv\Scripts\python.exe backend\manage.py check
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m ruff check backend ml
```

## Pull requests

El pull request debe explicar qué cambió, cómo se comprobó y qué tarea de Jira
atiende. El otro integrante revisa el cambio antes de integrarlo a `main`.

Los datos y métricas sintéticos deben nombrarse siempre como demostración; no se
deben presentar como mediciones oficiales de Jiquilpan.
