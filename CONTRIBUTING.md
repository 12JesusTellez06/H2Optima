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

- `feat(ms-zonas): agrega filtro de historial por zona`
- `fix(ms-pronosticos): corrige validación del nivel de tanque`
- `docs: explica instalación con Docker`
- `test: cubre el modo manual de predicción`
- `chore: actualiza dependencias de desarrollo`

No agregues `.env`, contraseñas, tokens, `.venv`, bases locales, cachés ni
archivos generados por el editor.

## Verificación obligatoria

Ejecuta las pruebas del microservicio que modificaste (no necesitan Docker):

```powershell
cd services\ms-pronosticos          # o ms-usuarios, ms-zonas, ms-notificaciones, web
python manage.py test --settings=config.settings_test

cd services\ms-ia
python -m pytest -q
```

Y comprueba que todo el sistema arranca junto:

```powershell
docker compose up -d --build
docker compose ps                    # los 9 contenedores deben estar "healthy"
```

## Reglas de los microservicios

- Un servicio **nunca** consulta la base de datos de otro: pide la información por su API.
- Si cambias la respuesta de una API, actualiza también a quien la consume
  (por ejemplo `services/web/portal/api.py` o `services/ms-pronosticos/pronosticos/clients.py`).
- Los cambios de modelos requieren su migración (`python manage.py makemigrations`).
- Los secretos solo viven en `.env`; nunca en el código.

## Pull requests

El pull request debe explicar qué cambió, cómo se comprobó y qué tarea de Jira
atiende. El otro integrante revisa el cambio antes de integrarlo a `main`.

Los datos y métricas sintéticos deben nombrarse siempre como demostración; no se
deben presentar como mediciones oficiales de Jiquilpan.
