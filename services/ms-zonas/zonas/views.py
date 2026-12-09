from datetime import timedelta

from django.db import connection
from django.db.models import Avg, Count, Sum
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.utils.dateparse import parse_date
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from .automation import InsufficientHistoryError, build_automatic_features
from .models import TelemetryReading, Zone

MAX_DAYS_AHEAD = 15


def serialize_zone(zone):
    return {
        "codigo": zone.code,
        "nombre": zone.name,
        "tipo": zone.settlement_type,
        "codigo_postal": zone.postal_code,
        "prioridad": zone.service_priority,
        "fuente": zone.official_reference,
    }


def prediction_window():
    first_reading = TelemetryReading.objects.order_by("observed_on").first()
    today = timezone.localdate()
    minimum = first_reading.observed_on + timedelta(days=7) if first_reading else today
    return minimum, today + timedelta(days=MAX_DAYS_AHEAD)


class HealthView(APIView):
    authentication_classes = ()
    permission_classes = (AllowAny,)

    def get(self, request):
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
        return Response({"status": "ok", "service": "ms-zonas"})


class ZoneListView(APIView):
    def get(self, request):
        zones = Zone.objects.filter(is_active=True).order_by("name")
        return Response([serialize_zone(zone) for zone in zones])


class ZoneDetailView(APIView):
    def get(self, request, code):
        return Response(serialize_zone(get_object_or_404(Zone, code=code, is_active=True)))


class CalendarView(APIView):
    def get(self, request):
        minimum, maximum = prediction_window()
        return Response({"fecha_minima": minimum.isoformat(), "fecha_maxima": maximum.isoformat()})


class ZoneFeaturesView(APIView):
    """Reúne automáticamente las variables que necesita el modelo de IA."""

    def get(self, request, code):
        zone = get_object_or_404(Zone, code=code, is_active=True)
        user = request.user
        if not user.is_boss and user.zone != zone.code:
            return Response(
                {"detalle": "Solo puedes consultar variables de tu región asignada."},
                status=status.HTTP_403_FORBIDDEN,
            )

        raw_date = request.query_params.get("fecha")
        target_date = parse_date(raw_date) if raw_date else None
        if raw_date and target_date is None:
            return Response({"fecha": ["Usa el formato AAAA-MM-DD."]}, status=400)
        target_date = target_date or timezone.localdate() + timedelta(days=1)
        if target_date > timezone.localdate() + timedelta(days=MAX_DAYS_AHEAD):
            return Response(
                {"fecha": [f"La fecha no puede superar los próximos {MAX_DAYS_AHEAD} días."]},
                status=status.HTTP_400_BAD_REQUEST,
            )
        previous = zone.telemetry_readings.filter(observed_on__lt=target_date).count()
        if previous < 7:
            first = zone.telemetry_readings.order_by("observed_on").first()
            detail = "La zona todavía no tiene siete días anteriores de información."
            if first:
                detail = (
                    "El primer día que puede analizarse para esta zona es "
                    f"{(first.observed_on + timedelta(days=7)).isoformat()}."
                )
            return Response({"fecha": [detail]}, status=status.HTTP_400_BAD_REQUEST)

        try:
            values, provenance = build_automatic_features(zone, target_date)
        except InsufficientHistoryError as error:
            return Response({"detalle": str(error)}, status=status.HTTP_422_UNPROCESSABLE_ENTITY)
        values["fecha"] = target_date.isoformat()
        return Response(
            {"zona": serialize_zone(zone), "valores": values, "procedencia": provenance}
        )


class HistoryView(APIView):
    """Historial diario consolidado de todas las zonas."""

    def get(self, request):
        minimum, maximum = prediction_window()
        days = (
            TelemetryReading.objects.values("observed_on")
            .annotate(
                total_consumption=Sum("consumption_m3"),
                average_tank=Avg("tank_level_pct"),
                zones_count=Count("zone", distinct=True),
            )
            .order_by("-observed_on")
        )
        return Response(
            {
                "zonas_activas": Zone.objects.filter(is_active=True).count(),
                "fecha_minima": minimum.isoformat(),
                "fecha_maxima": maximum.isoformat(),
                "dias": [
                    {
                        "fecha": day["observed_on"].isoformat(),
                        "zonas": day["zones_count"],
                        "consumo_total": float(day["total_consumption"] or 0),
                        "nivel_promedio": float(day["average_tank"] or 0),
                        "analizable": day["observed_on"] >= minimum,
                    }
                    for day in days
                ],
            }
        )
