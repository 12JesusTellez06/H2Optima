from django.db import connection
from django.db.models import Count
from django.utils import timezone
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from . import clients
from .models import DemandForecast
from .security import IsBoss
from .serializers import (
    AutomaticPredictionInputSerializer,
    ManualPredictionInputSerializer,
    serialize_forecast,
)

MANUAL_PROVENANCE = {
    "clima": "captura_manual",
    "telemetria": "captura_manual",
    "incidencias": ["captura_manual"],
    "operador": "captura_manual",
}
NUMERIC_FIELDS = (
    "temperatura_c",
    "precipitacion_mm",
    "humedad_pct",
    "nivel_tanque_pct",
    "horas_suministro",
    "reportes_fuga",
    "reportes_sin_agua",
    "consumo_ayer_m3",
    "consumo_hace_7_dias_m3",
    "promedio_consumo_7_dias_m3",
    "desviacion_consumo_7_dias_m3",
)


def client_ip(request):
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR", "")
    return forwarded.split(",")[0].strip() if forwarded else request.META.get("REMOTE_ADDR")


def error_response(error):
    """Convierte un error de otro microservicio en una respuesta para el cliente."""
    if isinstance(error, clients.ServiceUnavailable):
        return Response({"detalle": str(error)}, status=status.HTTP_503_SERVICE_UNAVAILABLE)
    data = error.data
    if isinstance(data, dict) and isinstance(data.get("detail"), str):
        data = {"detalle": data["detail"]}
    return Response(data, status=error.status_code)


class HealthView(APIView):
    authentication_classes = ()
    permission_classes = (AllowAny,)

    def get(self, request):
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
        return Response({"status": "ok", "service": "ms-pronosticos"})


class ModelStatusView(APIView):
    def get(self, request):
        try:
            return Response(clients.get_model_status(request.auth))
        except (clients.ServiceUnavailable, clients.ServiceError) as error:
            response = error_response(error)
            response.data = {"disponible": False, **response.data}
            return response


class DemandForecastView(APIView):
    """Orquesta un pronóstico completo.

    1. Valida la entrada y la región del trabajador.
    2. Obtiene las variables: de ms-zonas (automático) o del operador (manual).
    3. Pide la predicción a ms-ia.
    4. Guarda el resultado con folio y lo registra en la bitácora de ms-usuarios.
    """

    def post(self, request):
        user = request.user
        token = request.auth
        ip = client_ip(request)
        manual = request.data.get("modo") == "manual"
        mode_label = "manual" if manual else "automático"
        serializer_class = (
            ManualPredictionInputSerializer if manual else AutomaticPredictionInputSerializer
        )
        serializer = serializer_class(data=request.data)
        if not serializer.is_valid():
            clients.record_activity(
                token,
                client_ip=ip,
                description="Intentó generar un pronóstico con datos inválidos.",
                successful=False,
                metadata={"errors": serializer.errors},
            )
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        data = serializer.validated_data
        zone_code = data["zona"]

        if not user.is_boss and user.zone != zone_code:
            clients.record_activity(
                token,
                client_ip=ip,
                description="Intentó generar un pronóstico fuera de su región asignada.",
                successful=False,
                metadata={"zone": zone_code},
            )
            return Response(
                {"detalle": "Solo puedes generar pronósticos para tu región asignada."},
                status=status.HTTP_403_FORBIDDEN,
            )

        try:
            if manual:
                zone = clients.get_zone(zone_code, token)
                values = {field: data[field] for field in NUMERIC_FIELDS}
                values.update({"fecha": data["fecha"].isoformat(), "zona": zone["nombre"]})
                provenance = dict(MANUAL_PROVENANCE)
            else:
                features = clients.get_zone_features(zone_code, data.get("fecha"), token)
                zone = features["zona"]
                values = features["valores"]
                provenance = features["procedencia"]
            result = clients.predict_demand(values, token)
        except clients.ServiceError as error:
            if error.status_code == 404:
                return Response(
                    {"zona": ["La zona indicada no existe."]}, status=status.HTTP_400_BAD_REQUEST
                )
            clients.record_activity(
                token,
                client_ip=ip,
                description=f"No se generó el pronóstico para {zone_code}.",
                successful=False,
                metadata={"zone": zone_code, "status": error.status_code},
            )
            return error_response(error)
        except clients.ServiceUnavailable as error:
            clients.record_activity(
                token,
                client_ip=ip,
                description=f"Pronóstico no generado: {error.service} no disponible.",
                successful=False,
            )
            return error_response(error)

        interval = result["intervalo_aproximado_95_m3"]
        valve = valve_plan(result, values, provenance)
        provenance = {**provenance, "valvula": valve}
        forecast = DemandForecast.objects.create(
            created_by_id=user.id,
            created_by_email=user.email,
            created_by_name=user.name,
            created_by_role=user.role,
            zone_code=zone["codigo"],
            zone_name=zone["nombre"],
            target_date=values["fecha"],
            predicted_demand_m3=result["demanda_predicha_m3"],
            lower_bound_m3=interval["inferior"],
            upper_bound_m3=interval["superior"],
            demand_pressure=result["presion_demanda"],
            capture_mode=(DemandForecast.Mode.MANUAL if manual else DemandForecast.Mode.AUTOMATIC),
            model_version=str(result.get("version_modelo", "xgboost-v1"))[:80],
            feature_snapshot=values,
            provenance=provenance,
        )
        clients.record_activity(
            token,
            client_ip=ip,
            description=(
                f"Generó el pronóstico #{forecast.pk} para {zone['nombre']} en modo {mode_label}."
            ),
            metadata={
                "forecast_id": forecast.pk,
                "zone": zone["nombre"],
                "target_date": values["fecha"],
                "mode": "manual" if manual else "automatico",
            },
        )

        used = {
            "temperatura_c": values["temperatura_c"],
            "precipitacion_mm": values["precipitacion_mm"],
            "humedad_pct": values["humedad_pct"],
            "nivel_tanque_pct": values["nivel_tanque_pct"],
            "horas_suministro": values["horas_suministro"],
            "reportes_ultimos_7_dias": values["reportes_fuga"] + values["reportes_sin_agua"],
            "promedio_consumo_7_dias_m3": values["promedio_consumo_7_dias_m3"],
        }
        result.update(
            {
                "pronostico_id": forecast.pk,
                "zona_codigo": zone["codigo"],
                "modo_captura": "manual" if manual else "automatico",
                "variables_utilizadas": used,
                "variables_automaticas": used,
                "procedencia": provenance,
                "valvula": valve,
            }
        )
        return Response(result, status=status.HTTP_200_OK)


def valve_plan(result, values, provenance):
    """¿Cuánto tiempo dejar abierta la llave para entregar la demanda pronosticada?

    horas = demanda pronosticada (m³) ÷ caudal de la colonia (m³/h).
    El caudal sale del historial de ms-zonas; en captura manual se aproxima
    con el promedio de 7 días ÷ horas de suministro que escribió el operador.
    """
    operation = (provenance or {}).get("operacion") or {}
    flow = operation.get("caudal_m3h")
    source = "historial_7_dias"
    if not flow:
        hours_typed = float(values.get("horas_suministro") or 0)
        average = float(values.get("promedio_consumo_7_dias_m3") or 0)
        if hours_typed <= 0 or average <= 0:
            return None
        flow = average / hours_typed
        source = "captura_manual"
    flow = float(flow)
    interval = result["intervalo_aproximado_95_m3"]
    hours = float(result["demanda_predicha_m3"]) / flow
    usual = operation.get("horas_promedio_suministro") or values.get("horas_suministro")
    return {
        "horas": round(hours, 2),
        "minutos": round(hours * 60),
        "horas_min": round(float(interval["inferior"]) / flow, 2),
        "horas_max": round(float(interval["superior"]) / flow, 2),
        "caudal_m3h": round(flow, 2),
        "caudal_lps": round(flow * 1000 / 3600, 1),
        "horas_habituales": round(float(usual), 2) if usual else None,
        "excede_24_h": hours > 24,
        "fuente": source,
    }


class ForecastListView(APIView):
    """Consulta para jefatura: ?alcance=hoy  o  ?usuario=<id>."""

    permission_classes = (IsBoss,)

    def get(self, request):
        forecasts = DemandForecast.objects.all()
        if request.query_params.get("alcance") == "hoy":
            forecasts = forecasts.filter(created_at__date=timezone.localdate())
        user_id = request.query_params.get("usuario")
        if user_id:
            if not user_id.isdigit():
                return Response({"usuario": ["Debe ser numérico."]}, status=400)
            forecasts = forecasts.filter(created_by_id=int(user_id))
        zone = request.query_params.get("zona")
        if zone:
            forecasts = forecasts.filter(zone_code=zone)
        return Response([serialize_forecast(item) for item in forecasts[:500]])


class MyForecastsView(APIView):
    """Pronósticos del propio usuario (para su reporte diario): ?alcance=hoy."""

    def get(self, request):
        forecasts = DemandForecast.objects.filter(created_by_id=request.user.id)
        if request.query_params.get("alcance") == "hoy":
            forecasts = forecasts.filter(created_at__date=timezone.localdate())
        return Response([serialize_forecast(item) for item in forecasts[:200]])


class ForecastDetailView(APIView):
    def get(self, request, pk):
        forecast = DemandForecast.objects.filter(pk=pk).first()
        if forecast is None:
            return Response({"detalle": "Folio no encontrado."}, status=404)
        if not request.user.is_boss and forecast.created_by_id != request.user.id:
            return Response({"detalle": "No puedes consultar este folio."}, status=403)
        return Response(serialize_forecast(forecast))


class SummaryView(APIView):
    permission_classes = (IsBoss,)

    def get(self, request):
        per_user = (
            DemandForecast.objects.exclude(created_by_id=None)
            .values("created_by_id")
            .annotate(total=Count("id"))
        )
        return Response(
            {
                "hoy": DemandForecast.objects.filter(created_at__date=timezone.localdate()).count(),
                "total": DemandForecast.objects.count(),
                "por_usuario": {str(row["created_by_id"]): row["total"] for row in per_user},
            }
        )
