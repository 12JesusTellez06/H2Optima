from datetime import timedelta
from unittest.mock import patch

from django.utils import timezone
from rest_framework.test import APITestCase

from pronosticos import clients
from pronosticos.models import DemandForecast

from .tokens import make_token

TOMORROW = (timezone.localdate() + timedelta(days=1)).isoformat()
VALUES = {
    "fecha": TOMORROW,
    "zona": "Centro",
    "temperatura_c": 18.4,
    "precipitacion_mm": 0.2,
    "humedad_pct": 55.0,
    "nivel_tanque_pct": 70.1,
    "horas_suministro": 10.4,
    "reportes_fuga": 1,
    "reportes_sin_agua": 0,
    "consumo_ayer_m3": 1400.0,
    "consumo_hace_7_dias_m3": 1380.0,
    "promedio_consumo_7_dias_m3": 1390.0,
    "desviacion_consumo_7_dias_m3": 20.0,
}
FEATURES = {
    "zona": {"codigo": "JIQ-CEN", "nombre": "Centro"},
    "valores": VALUES,
    "procedencia": {"clima": "open_meteo", "telemetria": "SIMULATED"},
}
PREDICTION = {
    "fecha": TOMORROW,
    "zona": "Centro",
    "demanda_predicha_m3": 1450.5,
    "intervalo_aproximado_95_m3": {"inferior": 1370.0, "superior": 1531.0},
    "presion_demanda": "normal",
    "cambio_vs_promedio_7_dias_pct": 4.35,
    "modelo": "XGBoost",
    "version_modelo": "xgboost-v1",
}


@patch("pronosticos.clients.record_activity")
class ValvePlanTests(APITestCase):
    """Tiempo con la llave abierta = demanda ÷ caudal de la colonia."""

    def use_token(self, **kwargs):
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {make_token(**kwargs)}")

    @patch("pronosticos.clients.predict_demand", return_value=dict(PREDICTION))
    @patch(
        "pronosticos.clients.get_zone_features",
        return_value={
            **FEATURES,
            "procedencia": {
                **FEATURES["procedencia"],
                "operacion": {"caudal_m3h": 145.05, "horas_promedio_suministro": 9.5},
            },
        },
    )
    def test_automatic_plan_uses_the_zone_flow(self, features, predict, activity):
        self.use_token(zone="JIQ-CEN")
        response = self.client.post("/api/pronosticos/demanda/", {"zona": "JIQ-CEN"}, format="json")
        plan = response.data["valvula"]
        self.assertEqual(plan["horas"], 10.0)  # 1450.5 m³ ÷ 145.05 m³/h
        self.assertEqual(plan["minutos"], 600)
        self.assertEqual(plan["caudal_lps"], 40.3)
        self.assertEqual(plan["horas_min"], round(1370.0 / 145.05, 2))
        self.assertEqual(plan["horas_max"], round(1531.0 / 145.05, 2))
        self.assertEqual(plan["horas_habituales"], 9.5)
        self.assertEqual(plan["fuente"], "historial_7_dias")
        self.assertFalse(plan["excede_24_h"])
        saved = DemandForecast.objects.get(pk=response.data["pronostico_id"])
        self.assertEqual(saved.provenance["valvula"]["minutos"], 600)

    @patch("pronosticos.clients.predict_demand", return_value=dict(PREDICTION))
    @patch("pronosticos.clients.get_zone", return_value={"codigo": "JIQ-CEN", "nombre": "Centro"})
    def test_manual_plan_estimates_flow_from_typed_values(self, zone, predict, activity):
        self.use_token(zone="JIQ-CEN")
        payload = {**VALUES, "zona": "JIQ-CEN", "modo": "manual"}
        plan = self.client.post("/api/pronosticos/demanda/", payload, format="json").data["valvula"]
        self.assertEqual(plan["fuente"], "captura_manual")
        self.assertEqual(plan["caudal_m3h"], round(1390.0 / 10.4, 2))
        self.assertAlmostEqual(plan["horas"], 1450.5 / (1390.0 / 10.4), places=2)


@patch("pronosticos.clients.record_activity")
class DemandForecastTests(APITestCase):
    def use_token(self, **kwargs):
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {make_token(**kwargs)}")

    @patch("pronosticos.clients.predict_demand", return_value=dict(PREDICTION))
    @patch("pronosticos.clients.get_zone_features", return_value=FEATURES)
    def test_automatic_forecast_is_orchestrated_and_saved(self, features, predict, activity):
        self.use_token(user_id=7, zone="JIQ-CEN")
        response = self.client.post("/api/pronosticos/demanda/", {"zona": "JIQ-CEN"}, format="json")
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.data["modo_captura"], "automatico")
        forecast = DemandForecast.objects.get(pk=response.data["pronostico_id"])
        self.assertEqual(forecast.created_by_id, 7)
        self.assertEqual(forecast.zone_name, "Centro")
        self.assertEqual(float(forecast.predicted_demand_m3), 1450.5)
        predict.assert_called_once()
        self.assertIn("Generó el pronóstico", activity.call_args.kwargs["description"])

    @patch("pronosticos.clients.predict_demand", return_value=dict(PREDICTION))
    @patch("pronosticos.clients.get_zone", return_value={"codigo": "JIQ-CEN", "nombre": "Centro"})
    def test_manual_forecast_uses_operator_values(self, zone, predict, activity):
        self.use_token(zone="JIQ-CEN")
        payload = {**VALUES, "zona": "JIQ-CEN", "modo": "manual"}
        response = self.client.post("/api/pronosticos/demanda/", payload, format="json")
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.data["procedencia"]["clima"], "captura_manual")
        self.assertEqual(predict.call_args.args[0]["zona"], "Centro")

    def test_worker_cannot_forecast_other_region(self, activity):
        self.use_token(zone="JIQ-CEN")
        response = self.client.post("/api/pronosticos/demanda/", {"zona": "JIQ-PAL"}, format="json")
        self.assertEqual(response.status_code, 403)
        self.assertFalse(activity.call_args.kwargs["successful"])

    def test_invalid_manual_values_are_rejected(self, activity):
        self.use_token(zone="JIQ-CEN")
        payload = {**VALUES, "zona": "JIQ-CEN", "modo": "manual", "humedad_pct": 150}
        response = self.client.post("/api/pronosticos/demanda/", payload, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertIn("humedad_pct", response.data)

    @patch(
        "pronosticos.clients.get_zone_features", side_effect=clients.ServiceUnavailable("ms-zonas")
    )
    def test_returns_503_when_a_service_is_down(self, features, activity):
        self.use_token(zone="JIQ-CEN")
        response = self.client.post("/api/pronosticos/demanda/", {"zona": "JIQ-CEN"}, format="json")
        self.assertEqual(response.status_code, 503)
        self.assertIn("ms-zonas", response.data["detalle"])

    @patch(
        "pronosticos.clients.get_zone_features",
        side_effect=clients.ServiceError(400, {"fecha": ["El primer día que puede analizarse..."]}),
    )
    def test_passes_through_zone_validation_errors(self, features, activity):
        self.use_token(zone="JIQ-CEN")
        response = self.client.post("/api/pronosticos/demanda/", {"zona": "JIQ-CEN"}, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertIn("fecha", response.data)


class BossQueriesTests(APITestCase):
    def setUp(self):
        for user_id in (7, 7, 9):
            DemandForecast.objects.create(
                created_by_id=user_id,
                created_by_name=f"Usuario {user_id}",
                created_by_role="trabajador",
                zone_code="JIQ-CEN",
                zone_name="Centro",
                target_date=timezone.localdate(),
                predicted_demand_m3=1400,
                lower_bound_m3=1300,
                upper_bound_m3=1500,
                demand_pressure="media",
                model_version="test",
                feature_snapshot={},
                provenance={},
            )

    def test_worker_cannot_list_forecasts(self):
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {make_token()}")
        self.assertEqual(self.client.get("/api/pronosticos/registros/").status_code, 403)

    def test_boss_lists_today_and_per_worker(self):
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {make_token(role='jefe', zone=None)}")
        today = self.client.get("/api/pronosticos/registros/?alcance=hoy")
        mine = self.client.get("/api/pronosticos/registros/?usuario=7")
        summary = self.client.get("/api/pronosticos/resumen/")
        self.assertEqual(len(today.data), 3)
        self.assertEqual(len(mine.data), 2)
        self.assertEqual(mine.data[0]["demanda_m3"], 1400.0)
        self.assertEqual(summary.data["por_usuario"], {"7": 2, "9": 1})
        self.assertEqual(summary.data["hoy"], 3)

    def test_worker_lists_only_his_own_forecasts_of_today(self):
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {make_token(user_id=9)}")
        response = self.client.get("/api/pronosticos/registros/mios/?alcance=hoy")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]["creado_por"]["id"], 9)
