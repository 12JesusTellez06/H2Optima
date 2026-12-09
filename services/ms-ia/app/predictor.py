"""Carga del modelo XGBoost y cálculo de la predicción.

Este módulo no depende de FastAPI: se puede usar y probar por sí solo.
"""

import json
import logging
from datetime import date
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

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

FESTIVOS_APROX = {(1, 1), (2, 5), (3, 21), (5, 1), (9, 16), (11, 20), (12, 25)}
DRY_SEASON_MONTHS = (11, 12, 1, 2, 3, 4, 5)


class ModelArtifactError(RuntimeError):
    """El artefacto del modelo no existe o no cumple su contrato."""


class UnknownZoneError(ValueError):
    """La zona no formó parte del entrenamiento del modelo."""


def calendar_features(target: date) -> dict:
    return {
        "es_fin_semana": int(target.weekday() >= 5),
        "festivo_aprox": int((target.month, target.day) in FESTIVOS_APROX),
        "mes": target.month,
        "dia_semana": target.weekday(),
        "dia_ano": target.timetuple().tm_yday,
        "temporada_seca": int(target.month in DRY_SEASON_MONTHS),
    }


class DemandPredictor:
    def __init__(self, model_path: Path, metadata_path: Path, model=None):
        self.model_path = Path(model_path)
        self.metadata_path = Path(metadata_path)
        self._model = model
        self._metadata = None

    @property
    def metadata(self) -> dict:
        if self._metadata is None:
            if not self.metadata_path.exists():
                raise ModelArtifactError(
                    f"No se encontró el archivo de metadatos: {self.metadata_path}"
                )
            with self.metadata_path.open(encoding="utf-8-sig") as file:
                metadata = json.load(file)
            if tuple(metadata.get("columnas_modelo", ())) != MODEL_FEATURES:
                raise ModelArtifactError(
                    "Las variables del artefacto no coinciden con el contrato de ms-ia."
                )
            self._metadata = metadata
        return self._metadata

    @property
    def model(self):
        if self._model is None:
            if not self.model_path.exists():
                raise ModelArtifactError(f"No se encontró el modelo entrenado: {self.model_path}")
            self._model = joblib.load(self.model_path)
            logger.info("Modelo H2Optima cargado desde %s", self.model_path)
        return self._model

    @property
    def version(self) -> str:
        metadata = self.metadata
        return str(metadata.get("version_modelo") or metadata.get("version") or "xgboost-v1")

    def status(self) -> dict:
        metadata = self.metadata
        return {
            "disponible": self.model_path.exists() or self._model is not None,
            "modelo": "XGBoost",
            "version": self.version,
            "proyecto": metadata.get("proyecto"),
            "municipio": metadata.get("municipio"),
            "tipo_datos": metadata.get("tipo_datos"),
            "periodo_dataset": metadata.get("periodo_dataset"),
            "zonas_modelo": metadata.get("zonas_modelo", []),
            "variables": list(MODEL_FEATURES),
            "metricas_prueba": metadata.get("metricas_prueba", {}),
            "metricas_referencia": metadata.get("metricas_referencia", {}),
            "versiones_entrenamiento": metadata.get("versiones", {}),
        }

    def build_features(self, values: dict) -> pd.DataFrame:
        target = values["fecha"]
        row = {
            "zona": values["zona"],
            "temperatura_c": values["temperatura_c"],
            "precipitacion_mm": values["precipitacion_mm"],
            "humedad_pct": values["humedad_pct"],
            "nivel_tanque_pct": values["nivel_tanque_pct"],
            "horas_suministro": values["horas_suministro"],
            "reportes_fuga": values["reportes_fuga"],
            "reportes_sin_agua": values["reportes_sin_agua"],
            **calendar_features(target),
            "consumo_lag_1": values["consumo_ayer_m3"],
            "consumo_lag_7": values["consumo_hace_7_dias_m3"],
            "promedio_movil_7": values["promedio_consumo_7_dias_m3"],
            "desviacion_movil_7": values["desviacion_consumo_7_dias_m3"],
        }
        return pd.DataFrame([row], columns=MODEL_FEATURES)

    def predict(self, values: dict) -> dict:
        known_zones = self.metadata.get("zonas_modelo") or []
        if known_zones and values["zona"] not in known_zones:
            raise UnknownZoneError(
                f"La zona '{values['zona']}' no forma parte del modelo. "
                f"Zonas disponibles: {', '.join(known_zones)}."
            )
        features = self.build_features(values)
        prediction = float(np.asarray(self.model.predict(features)).reshape(-1)[0])
        rmse = float(self.metadata.get("metricas_prueba", {}).get("RMSE_m3", 0))
        margin = 1.96 * rmse
        reference = max(float(values["promedio_consumo_7_dias_m3"]), 1.0)
        ratio = prediction / reference

        if ratio >= 1.12:
            pressure = "alta"
        elif ratio >= 1.05:
            pressure = "media"
        else:
            pressure = "normal"

        return {
            "fecha": values["fecha"].isoformat(),
            "zona": values["zona"],
            "demanda_predicha_m3": round(prediction, 2),
            "intervalo_aproximado_95_m3": {
                "inferior": round(max(0.0, prediction - margin), 2),
                "superior": round(prediction + margin, 2),
            },
            "presion_demanda": pressure,
            "cambio_vs_promedio_7_dias_pct": round((ratio - 1) * 100, 2),
            "modelo": "XGBoost",
            "version_modelo": self.version,
            "tipo_datos_entrenamiento": self.metadata.get("tipo_datos"),
            "advertencia": (
                "Prototipo de apoyo a decisiones entrenado con datos sintéticos; "
                "requiere revisión humana."
            ),
        }
