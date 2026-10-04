import json
import logging
from functools import lru_cache
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from django.conf import settings

logger = logging.getLogger(__name__)

MODEL_FEATURES = (
    "zona",
    "temperatura_c",
    "precipitacion_mm",
    "humedad_pct",
    "nivel_tanque_pct",
    "horas_suministro",
    "reportes_fuga",
    "reportes_sin_agua",
    "es_fin_semana",
    "festivo_aprox",
    "mes",
    "dia_semana",
    "dia_ano",
    "temporada_seca",
    "consumo_lag_1",
    "consumo_lag_7",
    "promedio_movil_7",
    "desviacion_movil_7",
)

FESTIVOS_APROX = {
    (1, 1),
    (2, 5),
    (3, 21),
    (5, 1),
    (9, 16),
    (11, 20),
    (12, 25),
}


class ModelArtifactError(RuntimeError):
    """El artefacto del modelo no existe o no cumple su contrato."""


class DemandPredictionService:
    def __init__(self, model_path: Path, metadata_path: Path):
        self.model_path = Path(model_path)
        self.metadata_path = Path(metadata_path)
        self._model = None
        self._metadata = None

    @property
    def metadata(self):
        if self._metadata is None:
            if not self.metadata_path.exists():
                raise ModelArtifactError(
                    f"No se encontro el archivo de metadatos: {self.metadata_path}"
                )
            with self.metadata_path.open(encoding="utf-8-sig") as file:
                self._metadata = json.load(file)
            artifact_features = tuple(self._metadata.get("columnas_modelo", ()))
            if artifact_features != MODEL_FEATURES:
                raise ModelArtifactError(
                    "Las variables del artefacto no coinciden con el contrato de la API."
                )
        return self._metadata

    @property
    def model(self):
        if self._model is None:
            if not self.model_path.exists():
                raise ModelArtifactError(
                    f"No se encontro el modelo entrenado: {self.model_path}"
                )
            self._model = joblib.load(self.model_path)
            logger.info("Modelo H2Optima cargado desde %s", self.model_path)
        return self._model

    def status(self):
        metadata = self.metadata
        return {
            "disponible": self.model_path.exists(),
            "proyecto": metadata.get("proyecto"),
            "municipio": metadata.get("municipio"),
            "tipo_datos": metadata.get("tipo_datos"),
            "periodo_dataset": metadata.get("periodo_dataset"),
            "metricas_prueba": metadata.get("metricas_prueba", {}),
            "versiones_entrenamiento": metadata.get("versiones", {}),
        }

    def _build_features(self, values):
        date = values["fecha"]
        row = {
            "zona": values["zona"],
            "temperatura_c": values["temperatura_c"],
            "precipitacion_mm": values["precipitacion_mm"],
            "humedad_pct": values["humedad_pct"],
            "nivel_tanque_pct": values["nivel_tanque_pct"],
            "horas_suministro": values["horas_suministro"],
            "reportes_fuga": values["reportes_fuga"],
            "reportes_sin_agua": values["reportes_sin_agua"],
            "es_fin_semana": int(date.weekday() >= 5),
            "festivo_aprox": int((date.month, date.day) in FESTIVOS_APROX),
            "mes": date.month,
            "dia_semana": date.weekday(),
            "dia_ano": date.timetuple().tm_yday,
            "temporada_seca": int(date.month in (11, 12, 1, 2, 3, 4, 5)),
            "consumo_lag_1": values["consumo_ayer_m3"],
            "consumo_lag_7": values["consumo_hace_7_dias_m3"],
            "promedio_movil_7": values["promedio_consumo_7_dias_m3"],
            "desviacion_movil_7": values["desviacion_consumo_7_dias_m3"],
        }
        return pd.DataFrame([row], columns=MODEL_FEATURES)

    def predict(self, values):
        features = self._build_features(values)
        prediction = float(np.asarray(self.model.predict(features)).reshape(-1)[0])
        metrics = self.metadata.get("metricas_prueba", {})
        rmse = float(metrics.get("RMSE_m3", 0))
        margin = 1.96 * rmse
        reference = max(float(values["promedio_consumo_7_dias_m3"]), 1.0)
        demand_ratio = prediction / reference

        if demand_ratio >= 1.12:
            demand_pressure = "alta"
        elif demand_ratio >= 1.05:
            demand_pressure = "media"
        else:
            demand_pressure = "normal"

        return {
            "fecha": values["fecha"].isoformat(),
            "zona": values["zona"],
            "demanda_predicha_m3": round(prediction, 2),
            "intervalo_aproximado_95_m3": {
                "inferior": round(max(0.0, prediction - margin), 2),
                "superior": round(prediction + margin, 2),
            },
            "presion_demanda": demand_pressure,
            "cambio_vs_promedio_7_dias_pct": round((demand_ratio - 1) * 100, 2),
            "modelo": "XGBoost",
            "tipo_datos_entrenamiento": self.metadata.get("tipo_datos"),
            "advertencia": (
                "Prototipo de apoyo a decisiones entrenado con datos sintéticos; "
                "requiere revisión humana."
            ),
        }


@lru_cache(maxsize=1)
def get_prediction_service():
    return DemandPredictionService(
        model_path=Path(settings.H2OPTIMA_MODEL_PATH),
        metadata_path=Path(settings.H2OPTIMA_MODEL_METADATA_PATH),
    )
