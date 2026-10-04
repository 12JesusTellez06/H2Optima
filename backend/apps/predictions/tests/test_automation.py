from datetime import timedelta
from decimal import Decimal
from unittest.mock import patch

from django.test import TestCase
from django.utils import timezone

from apps.geography.models import Zone
from apps.incidents.models import DailyIncidentAggregate
from apps.predictions.automation import build_automatic_features
from apps.telemetry.models import TelemetryReading


class AutomaticFeatureBuilderTests(TestCase):
    def test_calculates_history_and_incidents_without_operator_input(self):
        zone = Zone.objects.create(code="JIQ-CEN", name="Centro", settlement_type="Colonia")
        target = timezone.localdate() + timedelta(days=1)
        for days_ago in range(1, 9):
            day = target - timedelta(days=days_ago)
            TelemetryReading.objects.create(
                zone=zone, observed_on=day, consumption_m3=Decimal(1200 + days_ago * 10),
                tank_level_pct=Decimal(70), supply_hours=Decimal(10), source="SIMULATED",
            )
        DailyIncidentAggregate.objects.create(
            zone=zone, reported_on=target - timedelta(days=1), leak_reports=2,
            no_water_reports=1, source="SIMULATED",
        )

        with patch("apps.predictions.automation.get_weather") as weather:
            weather.return_value = {
                "temperatura_c": 25.0, "precipitacion_mm": 1.2,
                "humedad_pct": 60.0, "source": "open_meteo",
            }
            values, provenance = build_automatic_features(zone, target)

        self.assertEqual(values["consumo_ayer_m3"], 1210.0)
        self.assertEqual(values["reportes_fuga"], 2)
        self.assertEqual(values["reportes_sin_agua"], 1)
        self.assertEqual(provenance["clima"], "open_meteo")
        self.assertEqual(provenance["lecturas_historicas"], 8)
