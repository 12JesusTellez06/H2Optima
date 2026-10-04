from datetime import timedelta

from django.test import TestCase
from django.utils import timezone

from apps.geography.models import Zone
from apps.predictions.serializers import AutomaticPredictionInputSerializer
from apps.telemetry.models import TelemetryReading


class AutomaticPredictionInputSerializerTests(TestCase):
    def setUp(self):
        self.zone = Zone.objects.create(code="JIQ-CEN", name="Centro", settlement_type="Colonia")
        for days_ago in range(11):
            TelemetryReading.objects.create(
                zone=self.zone,
                observed_on=timezone.localdate() - timedelta(days=days_ago),
                consumption_m3=1200,
                tank_level_pct=70,
                supply_hours=10,
                source="SIMULATED",
            )

    def test_accepts_only_zone_and_date(self):
        serializer = AutomaticPredictionInputSerializer(data={
            "zona": self.zone.code,
            "fecha": (timezone.localdate() + timedelta(days=1)).isoformat(),
        })
        self.assertTrue(serializer.is_valid(), serializer.errors)
        self.assertEqual(serializer.validated_data["zona"], self.zone)

    def test_defaults_to_tomorrow(self):
        serializer = AutomaticPredictionInputSerializer(data={"zona": self.zone.code})
        self.assertTrue(serializer.is_valid(), serializer.errors)
        expected_date = timezone.localdate() + timedelta(days=1)
        self.assertEqual(serializer.validated_data["fecha"], expected_date)

    def test_accepts_a_historical_day_with_enough_previous_readings(self):
        serializer = AutomaticPredictionInputSerializer(data={
            "zona": self.zone.code,
            "fecha": (timezone.localdate() - timedelta(days=1)).isoformat(),
        })
        self.assertTrue(serializer.is_valid(), serializer.errors)

    def test_rejects_date_beyond_weather_window(self):
        serializer = AutomaticPredictionInputSerializer(data={
            "zona": self.zone.code,
            "fecha": (timezone.localdate() + timedelta(days=16)).isoformat(),
        })
        self.assertFalse(serializer.is_valid())
        self.assertIn("fecha", serializer.errors)
