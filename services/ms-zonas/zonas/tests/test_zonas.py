from datetime import timedelta

from django.core.management import call_command
from django.utils import timezone
from rest_framework.test import APITestCase

from zonas.models import TelemetryReading, Zone

from .tokens import make_token


class ZonasApiTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_jiquilpan", verbosity=0)

    def use_token(self, **kwargs):
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {make_token(**kwargs)}")

    def test_requires_token(self):
        self.assertEqual(self.client.get("/api/zonas/zonas/").status_code, 401)

    def test_health_is_public(self):
        self.assertEqual(self.client.get("/api/zonas/health/").data["status"], "ok")

    def test_lists_the_ten_real_zones(self):
        self.use_token()
        response = self.client.get("/api/zonas/zonas/")
        self.assertEqual(len(response.data), 10)
        self.assertIn("Centro", [zone["nombre"] for zone in response.data])

    def test_seed_if_empty_does_not_duplicate(self):
        call_command("seed_jiquilpan", "--si-vacio", verbosity=0)
        self.assertEqual(Zone.objects.count(), 10)
        self.assertEqual(TelemetryReading.objects.count(), 310)

    def test_builds_automatic_variables_for_tomorrow(self):
        self.use_token(zone="JIQ-CEN")
        response = self.client.get("/api/zonas/zonas/JIQ-CEN/variables/")
        self.assertEqual(response.status_code, 200, response.content)
        values = response.data["valores"]
        self.assertEqual(values["zona"], "Centro")
        self.assertEqual(values["fecha"], (timezone.localdate() + timedelta(days=1)).isoformat())
        self.assertEqual(response.data["procedencia"]["clima"], "climatologia_de_respaldo")
        for key in ("consumo_ayer_m3", "promedio_consumo_7_dias_m3", "nivel_tanque_pct"):
            self.assertGreater(values[key], 0)
        # Caudal real de la colonia: consumo de 7 días ÷ horas de suministro.
        operation = response.data["procedencia"]["operacion"]
        self.assertEqual(operation["dias"], 7)
        self.assertGreater(operation["caudal_m3h"], 0)
        expected = values["promedio_consumo_7_dias_m3"] / operation["horas_promedio_suministro"]
        self.assertAlmostEqual(operation["caudal_m3h"], expected, delta=1)

    def test_worker_cannot_read_another_region(self):
        self.use_token(zone="JIQ-CEN")
        response = self.client.get("/api/zonas/zonas/JIQ-PAL/variables/")
        self.assertEqual(response.status_code, 403)

    def test_boss_can_read_any_region(self):
        self.use_token(role="jefe", zone=None)
        self.assertEqual(self.client.get("/api/zonas/zonas/JIQ-PAL/variables/").status_code, 200)

    def test_rejects_dates_too_far_or_without_history(self):
        self.use_token(zone="JIQ-CEN")
        far = (timezone.localdate() + timedelta(days=30)).isoformat()
        early = (timezone.localdate() - timedelta(days=28)).isoformat()
        self.assertEqual(
            self.client.get(f"/api/zonas/zonas/JIQ-CEN/variables/?fecha={far}").status_code, 400
        )
        response = self.client.get(f"/api/zonas/zonas/JIQ-CEN/variables/?fecha={early}")
        self.assertEqual(response.status_code, 400)
        self.assertIn("primer día", response.data["fecha"][0])

    def test_history_has_31_days(self):
        self.use_token()
        response = self.client.get("/api/zonas/historial/")
        self.assertEqual(len(response.data["dias"]), 31)
        self.assertEqual(response.data["zonas_activas"], 10)
        self.assertFalse(response.data["dias"][-1]["analizable"])
        self.assertTrue(response.data["dias"][0]["analizable"])
