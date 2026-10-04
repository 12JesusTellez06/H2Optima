from datetime import date
from pathlib import Path

import numpy as np
from django.test import SimpleTestCase

from apps.predictions.services import MODEL_FEATURES, DemandPredictionService


class FakeModel:
    def predict(self, features):
        assert tuple(features.columns) == MODEL_FEATURES
        return np.array([1400.0])


class DemandPredictionServiceTests(SimpleTestCase):
    def setUp(self):
        self.service = DemandPredictionService(Path("unused.joblib"), Path("unused.json"))
        self.service._model = FakeModel()
        self.service._metadata = {
            "columnas_modelo": list(MODEL_FEATURES),
            "tipo_datos": "SINTETICOS_DE_DEMOSTRACION_NO_OFICIALES",
            "metricas_prueba": {"RMSE_m3": 40.0},
        }

    def values(self):
        return {
            "fecha": date(2026, 1, 3),
            "zona": "Centro",
            "temperatura_c": 24.0,
            "precipitacion_mm": 0.0,
            "humedad_pct": 58.0,
            "nivel_tanque_pct": 68.0,
            "horas_suministro": 10.0,
            "reportes_fuga": 0,
            "reportes_sin_agua": 0,
            "consumo_ayer_m3": 1320.0,
            "consumo_hace_7_dias_m3": 1290.0,
            "promedio_consumo_7_dias_m3": 1300.0,
            "desviacion_consumo_7_dias_m3": 55.0,
        }

    def test_builds_calendar_features_without_using_future_target(self):
        features = self.service._build_features(self.values())

        self.assertEqual(features.loc[0, "es_fin_semana"], 1)
        self.assertEqual(features.loc[0, "mes"], 1)
        self.assertEqual(features.loc[0, "temporada_seca"], 1)
        self.assertEqual(features.loc[0, "consumo_lag_1"], 1320.0)

    def test_returns_prediction_and_approximate_interval(self):
        result = self.service.predict(self.values())

        self.assertEqual(result["demanda_predicha_m3"], 1400.0)
        self.assertEqual(result["presion_demanda"], "media")
        self.assertEqual(result["intervalo_aproximado_95_m3"]["inferior"], 1321.6)
        self.assertEqual(result["intervalo_aproximado_95_m3"]["superior"], 1478.4)
