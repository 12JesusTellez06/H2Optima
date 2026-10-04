from datetime import timedelta

from django.utils import timezone
from rest_framework import serializers

from apps.geography.models import Zone


class AutomaticPredictionInputSerializer(serializers.Serializer):
    fecha = serializers.DateField(required=False)
    zona = serializers.SlugRelatedField(
        slug_field="code", queryset=Zone.objects.filter(is_active=True)
    )

    def validate(self, attrs):
        attrs.setdefault("fecha", timezone.localdate() + timedelta(days=1))
        target_date = attrs["fecha"]
        zone = attrs["zona"]
        if target_date > timezone.localdate() + timedelta(days=15):
            raise serializers.ValidationError(
                {"fecha": "La fecha no puede superar los próximos 15 días."}
            )
        previous_readings = zone.telemetry_readings.filter(
            observed_on__lt=target_date
        ).count()
        if previous_readings < 7:
            first_reading = zone.telemetry_readings.order_by("observed_on").first()
            detail = "La zona todavía no tiene siete días anteriores de información."
            if first_reading:
                detail = (
                    "El primer día que puede analizarse para esta zona es "
                    f"{(first_reading.observed_on + timedelta(days=7)).isoformat()}."
                )
            raise serializers.ValidationError({"fecha": detail})
        return attrs


class ManualPredictionInputSerializer(serializers.Serializer):
    modo = serializers.HiddenField(default="manual")
    fecha = serializers.DateField()
    zona = serializers.SlugRelatedField(
        slug_field="code", queryset=Zone.objects.filter(is_active=True)
    )
    temperatura_c = serializers.FloatField(min_value=-5, max_value=50)
    precipitacion_mm = serializers.FloatField(min_value=0, max_value=500)
    humedad_pct = serializers.FloatField(min_value=0, max_value=100)
    nivel_tanque_pct = serializers.FloatField(min_value=0, max_value=100)
    horas_suministro = serializers.FloatField(min_value=0, max_value=24)
    reportes_fuga = serializers.IntegerField(min_value=0, max_value=10000)
    reportes_sin_agua = serializers.IntegerField(min_value=0, max_value=10000)
    consumo_ayer_m3 = serializers.FloatField(min_value=0)
    consumo_hace_7_dias_m3 = serializers.FloatField(min_value=0)
    promedio_consumo_7_dias_m3 = serializers.FloatField(min_value=0)
    desviacion_consumo_7_dias_m3 = serializers.FloatField(min_value=0)

    def validate_fecha(self, value):
        if value > timezone.localdate() + timedelta(days=15):
            raise serializers.ValidationError(
                "La fecha no puede superar los próximos 15 días."
            )
        return value

    def validate(self, attrs):
        if (
            attrs["promedio_consumo_7_dias_m3"] == 0
            and attrs["consumo_ayer_m3"] > 0
        ):
            raise serializers.ValidationError(
                {"promedio_consumo_7_dias_m3": "No puede ser cero si existe consumo previo."}
            )
        return attrs
