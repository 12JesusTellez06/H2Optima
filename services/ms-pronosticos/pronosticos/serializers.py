from datetime import timedelta

from django.utils import timezone
from rest_framework import serializers

MAX_DAYS_AHEAD = 15


def validate_target_date(value):
    if value > timezone.localdate() + timedelta(days=MAX_DAYS_AHEAD):
        raise serializers.ValidationError(
            f"La fecha no puede superar los próximos {MAX_DAYS_AHEAD} días."
        )
    return value


class AutomaticPredictionInputSerializer(serializers.Serializer):
    fecha = serializers.DateField(required=False, validators=[validate_target_date])
    zona = serializers.CharField(max_length=16, help_text="Clave de zona, p. ej. JIQ-CEN")


class ManualPredictionInputSerializer(serializers.Serializer):
    fecha = serializers.DateField(validators=[validate_target_date])
    zona = serializers.CharField(max_length=16)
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

    def validate(self, attrs):
        if attrs["promedio_consumo_7_dias_m3"] == 0 and attrs["consumo_ayer_m3"] > 0:
            raise serializers.ValidationError(
                {"promedio_consumo_7_dias_m3": "No puede ser cero si existe consumo previo."}
            )
        return attrs


def serialize_forecast(forecast):
    return {
        "id": forecast.pk,
        "creado_por": {
            "id": forecast.created_by_id,
            "nombre_completo": forecast.created_by_name or forecast.created_by_email,
            "email": forecast.created_by_email,
            "rol": forecast.created_by_role,
        }
        if forecast.created_by_id
        else None,
        "zona": {"codigo": forecast.zone_code, "nombre": forecast.zone_name},
        "fecha_objetivo": forecast.target_date.isoformat(),
        "demanda_m3": float(forecast.predicted_demand_m3),
        "inferior_m3": float(forecast.lower_bound_m3),
        "superior_m3": float(forecast.upper_bound_m3),
        "presion": forecast.demand_pressure,
        "modo": forecast.capture_mode,
        "modelo": forecast.model_name,
        "version_modelo": forecast.model_version,
        "variables": forecast.feature_snapshot,
        "procedencia": forecast.provenance,
        "creado": forecast.created_at.isoformat(),
    }
