# Inteligencia artificial y optimizacion

## Prediccion

La primera comparacion usara un promedio historico por dia de la semana como linea base. XGBoost solo se aceptara si reduce el error en validacion temporal.

Variables candidatas:

- consumo previo por zona;
- dia de la semana y temporada;
- temperatura y lluvia;
- nivel de tanques;
- disponibilidad de fuentes;
- incidencias agregadas.

## Optimizacion

El optimizador propondra horarios sujetos a volumen disponible, capacidad de tanque, duracion minima y maxima, prioridad, equidad y restricciones operativas documentadas.

Las salidas son recomendaciones. El sistema no envia ordenes automaticas a valvulas; toda accion requiere autorizacion humana.

## Artefacto integrado

El modelo activo se encuentra en:

- `ml/artifacts/h2optima_xgboost_pipeline.joblib`;
- `ml/artifacts/metadatos_modelo.json`.

El backend lo carga de forma diferida la primera vez que se consulta la API y lo reutiliza durante la vida del proceso. La API no reentrena el modelo.

El pickle generado en Colab puede no ser portable entre Linux y Windows. Para reconstruir el pipeline en la plataforma local con el mismo dataset e hiperparametros:

```powershell
.\.venv\Scripts\python.exe ml\rebuild_model.py
```

El proceso verifica que el nuevo artefacto pueda volver a cargarse y tambien exporta el booster de XGBoost en su formato JSON nativo.

El artefacto actual fue entrenado con datos sinteticos. Las metricas solo demuestran el funcionamiento tecnico del prototipo y no equivalen a una validacion operativa con datos reales de Jiquilpan.

