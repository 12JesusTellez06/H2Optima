# ms-ia

Microservicio de **inteligencia artificial**. Expone el modelo XGBoost con FastAPI.
No tiene base de datos.

- Ruta en el gateway: `/api/ia/`
- Documentación interactiva: <http://localhost:8080/api/ia/docs>
- El modelo se monta desde `ml/artifacts/` (volumen de solo lectura).

| Archivo | Qué hace |
| --- | --- |
| `app/predictor.py` | Carga el modelo una vez, arma las 18 columnas y calcula demanda, intervalo y presión. |
| `app/main.py` | API FastAPI, validación con Pydantic y verificación del JWT. |

Para usar un modelo nuevo: reemplaza los archivos de `ml/artifacts/` y ejecuta
`docker compose restart ms-ia`.

Pruebas: `python -m pytest -q`
