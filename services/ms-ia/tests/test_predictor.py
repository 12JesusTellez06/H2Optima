import json
from datetime import date
from pathlib import Path

import pytest

from app.predictor import (
    MODEL_FEATURES,
    DemandPredictor,
    ModelArtifactError,
    UnknownZoneError,
    calendar_features,
)

ARTIFACTS = Path(__file__).resolve().parents[3] / "ml" / "artifacts"


class FakeModel:
    def __init__(self, value):
        self.value = value
        self.received = None

    def predict(self, frame):
        self.received = frame
        return [self.value]


def sample(**overrides):
    values = {
        "fecha": date(2026, 12, 25),
        "zona": "Centro",
        "temperatura_c": 18.4,
        "precipitacion_mm": 0.2,
        "humedad_pct": 55,
        "nivel_tanque_pct": 70,
        "horas_suministro": 10,
        "reportes_fuga": 1,
        "reportes_sin_agua": 0,
        "consumo_ayer_m3": 1380,
        "consumo_hace_7_dias_m3": 1370,
        "promedio_consumo_7_dias_m3": 1000,
        "desviacion_consumo_7_dias_m3": 30,
    }
    values.update(overrides)
    return values


def predictor_with(value):
    model = FakeModel(value)
    return DemandPredictor(ARTIFACTS / "x.joblib", ARTIFACTS / "metadatos_modelo.json", model)


def test_calendar_features_for_christmas():
    features = calendar_features(date(2026, 12, 25))
    assert features["festivo_aprox"] == 1
    assert features["temporada_seca"] == 1
    assert features["dia_ano"] == 359


def test_builds_the_18_model_columns_in_order():
    predictor = predictor_with(1100)
    frame = predictor.build_features(sample())
    assert tuple(frame.columns) == MODEL_FEATURES


@pytest.mark.parametrize(("value", "pressure"), [(1000, "normal"), (1060, "media"), (1200, "alta")])
def test_classifies_demand_pressure(value, pressure):
    result = predictor_with(value).predict(sample())
    assert result["presion_demanda"] == pressure
    assert result["intervalo_aproximado_95_m3"]["inferior"] < value


def test_rejects_zone_unknown_to_the_model():
    with pytest.raises(UnknownZoneError):
        predictor_with(1000).predict(sample(zona="Atlántida"))


def test_missing_metadata_is_reported(tmp_path):
    predictor = DemandPredictor(tmp_path / "m.joblib", tmp_path / "meta.json")
    with pytest.raises(ModelArtifactError):
        predictor.status()


def test_status_reads_real_metadata():
    status = predictor_with(1).status()
    metadata = json.loads((ARTIFACTS / "metadatos_modelo.json").read_text(encoding="utf-8-sig"))
    assert status["metricas_prueba"] == metadata["metricas_prueba"]
    assert len(status["zonas_modelo"]) == 10
