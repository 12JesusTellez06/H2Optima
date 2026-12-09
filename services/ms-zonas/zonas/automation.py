import json
import math
from datetime import timedelta
from statistics import mean, pstdev
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from django.conf import settings
from django.utils import timezone

from .models import DailyIncidentAggregate, TelemetryReading

JIQUILPAN_LATITUDE = 19.9948
JIQUILPAN_LONGITUDE = -102.7191


class InsufficientHistoryError(ValueError):
    """La zona no tiene suficientes lecturas para generar variables confiables."""


def _fallback_weather(target_date):
    monthly_temperature = {
        1: 18.0,
        2: 19.4,
        3: 21.7,
        4: 24.0,
        5: 25.1,
        6: 23.5,
        7: 22.1,
        8: 22.0,
        9: 21.7,
        10: 21.1,
        11: 19.7,
        12: 18.4,
    }
    rainy_month = target_date.month in (6, 7, 8, 9)
    return {
        "temperatura_c": monthly_temperature[target_date.month],
        "precipitacion_mm": 3.5 if rainy_month else 0.2,
        "humedad_pct": 72.0 if rainy_month else 55.0,
        "source": "climatologia_de_respaldo",
    }


def get_weather(target_date):
    params = {
        "latitude": JIQUILPAN_LATITUDE,
        "longitude": JIQUILPAN_LONGITUDE,
        "daily": "temperature_2m_mean,precipitation_sum",
        "hourly": "relative_humidity_2m",
        "timezone": "America/Mexico_City",
        "start_date": target_date.isoformat(),
        "end_date": target_date.isoformat(),
    }
    endpoint = (
        "https://archive-api.open-meteo.com/v1/archive"
        if target_date < timezone.localdate()
        else "https://api.open-meteo.com/v1/forecast"
    )
    if not settings.WEATHER_ENABLED:
        return _fallback_weather(target_date)
    request = Request(
        f"{endpoint}?{urlencode(params)}",
        headers={"User-Agent": "H2Optima/1.0"},
    )
    try:
        with urlopen(request, timeout=settings.WEATHER_TIMEOUT_SECONDS) as response:
            payload = json.load(response)
        temperatures = payload["daily"]["temperature_2m_mean"]
        rainfall = payload["daily"]["precipitation_sum"]
        humidity = payload["hourly"]["relative_humidity_2m"]
        if not temperatures or not rainfall or not humidity:
            raise ValueError("Respuesta meteorológica incompleta")
        valid_humidity = [float(value) for value in humidity if value is not None]
        return {
            "temperatura_c": float(temperatures[0]),
            "precipitacion_mm": float(rainfall[0]),
            "humedad_pct": round(mean(valid_humidity), 2),
            "source": (
                "open_meteo_historico" if target_date < timezone.localdate() else "open_meteo"
            ),
        }
    except (OSError, TimeoutError, KeyError, TypeError, ValueError, json.JSONDecodeError):
        return _fallback_weather(target_date)


def supply_flow(readings):
    """Caudal real con que se ha surtido la colonia (m³/h).

    Se calcula con las mismas lecturas de los últimos 7 días:
    consumo total ÷ horas totales de suministro.
    """
    hours = sum(float(reading.supply_hours) for reading in readings)
    volume = sum(float(reading.consumption_m3) for reading in readings)
    if hours <= 0 or volume <= 0:
        return None
    return {
        "caudal_m3h": round(volume / hours, 2),
        "horas_promedio_suministro": round(hours / len(readings), 2),
        "dias": len(readings),
        "metodo": "consumo de 7 días ÷ horas de suministro de 7 días",
    }


def build_automatic_features(zone, target_date):
    readings = list(
        TelemetryReading.objects.filter(zone=zone, observed_on__lt=target_date).order_by(
            "-observed_on"
        )[:8]
    )
    if len(readings) < 7:
        raise InsufficientHistoryError(
            f"{zone.name} necesita al menos 7 lecturas históricas; "
            f"actualmente tiene {len(readings)}."
        )

    latest = readings[0]
    seven_day = readings[:7]
    seven_values = [float(reading.consumption_m3) for reading in seven_day]
    lag_7_date = target_date - timedelta(days=7)
    lag_7 = next(
        (reading for reading in readings if reading.observed_on == lag_7_date),
        readings[min(6, len(readings) - 1)],
    )
    incidents = DailyIncidentAggregate.objects.filter(
        zone=zone, reported_on__gte=target_date - timedelta(days=7), reported_on__lt=target_date
    )
    weather = get_weather(target_date)

    values = {
        "fecha": target_date,
        "zona": zone.name,
        "temperatura_c": weather["temperatura_c"],
        "precipitacion_mm": weather["precipitacion_mm"],
        "humedad_pct": weather["humedad_pct"],
        "nivel_tanque_pct": float(latest.tank_level_pct),
        "horas_suministro": float(latest.supply_hours),
        "reportes_fuga": sum(item.leak_reports for item in incidents),
        "reportes_sin_agua": sum(item.no_water_reports for item in incidents),
        "consumo_ayer_m3": float(latest.consumption_m3),
        "consumo_hace_7_dias_m3": float(lag_7.consumption_m3),
        "promedio_consumo_7_dias_m3": round(mean(seven_values), 2),
        "desviacion_consumo_7_dias_m3": round(pstdev(seven_values), 2),
    }
    numeric_values = (value for key, value in values.items() if key not in ("fecha", "zona"))
    if not all(math.isfinite(float(value)) for value in numeric_values):
        raise ValueError("Se detectaron variables no finitas en el historial.")
    provenance = {
        "clima": weather["source"],
        "telemetria": latest.source,
        "incidencias": sorted({item.source for item in incidents}) or ["sin_reportes"],
        "lecturas_historicas": len(readings),
        "ultima_lectura": latest.observed_on.isoformat(),
        "operacion": supply_flow(seven_day),
    }
    return values, provenance
