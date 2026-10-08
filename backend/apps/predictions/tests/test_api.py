from datetime import timedelta
from unittest.mock import Mock, patch

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import ActivityLog, OperatorProfile
from apps.forecasting.models import DemandForecast
from apps.geography.models import Zone
from apps.telemetry.models import TelemetryReading


class DemandPredictionAPITests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = get_user_model().objects.create_user(
            username="operador@jiquilpan.gob.mx",
            password="Temporal@",
        )
        self.client.force_authenticate(self.user)
        self.zone = Zone.objects.create(code="JIQ-CEN", name="Centro", settlement_type="Colonia")
        OperatorProfile.objects.create(
            user=self.user,
            paternal_surname="Operador",
            zone=self.zone,
        )
        self.target_date = timezone.localdate() + timedelta(days=1)
        self.payload = {"fecha": self.target_date.isoformat(), "zona": self.zone.code}
        for days_ago in range(1, 8):
            TelemetryReading.objects.create(
                zone=self.zone,
                observed_on=self.target_date - timedelta(days=days_ago),
                consumption_m3=1200,
                tank_level_pct=70,
                supply_hours=10,
                source="SIMULATED",
            )

    @patch("apps.predictions.views.build_automatic_features")
    @patch("apps.predictions.views.get_prediction_service")
    def test_predicts_from_two_inputs_and_creates_audit_record(
        self, service_factory, feature_builder
    ):
        values = {
            "fecha": self.target_date, "zona": "Centro", "temperatura_c": 24,
            "precipitacion_mm": 0, "humedad_pct": 58, "nivel_tanque_pct": 68,
            "horas_suministro": 10, "reportes_fuga": 1, "reportes_sin_agua": 0,
            "consumo_ayer_m3": 1320, "consumo_hace_7_dias_m3": 1290,
            "promedio_consumo_7_dias_m3": 1300, "desviacion_consumo_7_dias_m3": 55,
        }
        feature_builder.return_value = (values, {"clima": "open_meteo"})
        service = Mock()
        service.metadata = {"artefacto_plataforma": "test"}
        service.predict.return_value = {
            "fecha": self.target_date.isoformat(), "zona": "Centro",
            "demanda_predicha_m3": 1400.0,
            "intervalo_aproximado_95_m3": {"inferior": 1320.0, "superior": 1480.0},
            "presion_demanda": "media", "cambio_vs_promedio_7_dias_pct": 7.69,
        }
        service_factory.return_value = service

        response = self.client.post(reverse("predictions:demand"), self.payload, format="json")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["demanda_predicha_m3"], 1400.0)
        self.assertEqual(DemandForecast.objects.count(), 1)
        self.assertEqual(DemandForecast.objects.get().created_by, self.user)
        self.assertTrue(
            ActivityLog.objects.filter(
                user=self.user, action=ActivityLog.Action.FORECAST
            ).exists()
        )
        feature_builder.assert_called_once_with(self.zone, self.target_date)

    def test_rejects_unknown_zone(self):
        self.payload["zona"] = "JIQ-NO-EXISTE"
        response = self.client.post(reverse("predictions:demand"), self.payload, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertIn("zona", response.data)

    def test_rejects_a_zone_outside_the_worker_region(self):
        other_zone = Zone.objects.create(
            code="JIQ-SEL", name="La Selva", settlement_type="Colonia"
        )
        for days_ago in range(1, 8):
            TelemetryReading.objects.create(
                zone=other_zone,
                observed_on=self.target_date - timedelta(days=days_ago),
                consumption_m3=1200,
                tank_level_pct=70,
                supply_hours=10,
                source="SIMULATED",
            )
        response = self.client.post(
            reverse("predictions:demand"),
            {"fecha": self.target_date.isoformat(), "zona": other_zone.code},
            format="json",
        )

        self.assertEqual(response.status_code, 403)
        self.assertIn("región asignada", response.data["detalle"])

    @patch("apps.predictions.views.build_automatic_features")
    @patch("apps.predictions.views.get_prediction_service")
    def test_manual_mode_uses_operator_values(self, service_factory, feature_builder):
        service = Mock()
        service.metadata = {"artefacto_plataforma": "test"}
        service.predict.return_value = {
            "fecha": self.target_date.isoformat(), "zona": "Centro",
            "demanda_predicha_m3": 1410.0,
            "intervalo_aproximado_95_m3": {"inferior": 1330.0, "superior": 1490.0},
            "presion_demanda": "media", "cambio_vs_promedio_7_dias_pct": 8.46,
        }
        service_factory.return_value = service
        payload = {
            "modo": "manual", "fecha": self.target_date.isoformat(), "zona": self.zone.code,
            "temperatura_c": 28, "precipitacion_mm": 0, "humedad_pct": 52,
            "nivel_tanque_pct": 61, "horas_suministro": 9, "reportes_fuga": 2,
            "reportes_sin_agua": 1, "consumo_ayer_m3": 1320,
            "consumo_hace_7_dias_m3": 1290, "promedio_consumo_7_dias_m3": 1300,
            "desviacion_consumo_7_dias_m3": 55,
        }

        response = self.client.post(reverse("predictions:demand"), payload, format="json")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["modo_captura"], "manual")
        self.assertEqual(response.data["procedencia"]["operador"], "captura_manual")
        feature_builder.assert_not_called()


class DashboardTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username="operador@jiquilpan.gob.mx",
            password="Temporal@",
        )

    def test_dashboard_requires_an_authenticated_operator(self):
        response = self.client.get(reverse("dashboard:forecast"))

        self.assertRedirects(
            response,
            f"{reverse('accounts:access')}?next={reverse('dashboard:forecast')}",
        )

    def test_home_opens_access_for_anonymous_user(self):
        response = self.client.get(reverse("dashboard:home"))

        self.assertRedirects(response, reverse("accounts:access"))

    def test_navigation_uses_separate_pages(self):
        self.client.force_login(self.user)
        zone = Zone.objects.create(code="JIQ-SEL", name="La Selva", settlement_type="Colonia")
        OperatorProfile.objects.create(
            user=self.user,
            paternal_surname="Operador",
            zone=zone,
        )
        root = self.client.get(reverse("dashboard:home"))
        forecast = self.client.get(reverse("dashboard:forecast"))
        methodology = self.client.get(reverse("dashboard:methodology"))
        self.assertRedirects(root, reverse("dashboard:forecast"))
        self.assertContains(forecast, "Automático cuando conviene")
        self.assertContains(forecast, "La Selva")
        self.assertContains(methodology, "Todos los días registrados")
