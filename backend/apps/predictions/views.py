from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.activity import log_activity
from apps.accounts.models import ActivityLog
from apps.forecasting.models import DemandForecast

from .automation import InsufficientHistoryError, build_automatic_features
from .serializers import (
    AutomaticPredictionInputSerializer,
    ManualPredictionInputSerializer,
)
from .services import ModelArtifactError, get_prediction_service


class ModelStatusAPIView(APIView):
    permission_classes = (IsAuthenticated,)

    def get(self, request):
        try:
            return Response(get_prediction_service().status())
        except ModelArtifactError as error:
            return Response(
                {"disponible": False, "detalle": str(error)},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )


class DemandPredictionAPIView(APIView):
    permission_classes = (IsAuthenticated,)

    def post(self, request):
        manual_mode = request.data.get("modo") == "manual"
        serializer_class = (
            ManualPredictionInputSerializer
            if manual_mode
            else AutomaticPredictionInputSerializer
        )
        serializer = serializer_class(data=request.data)
        if not serializer.is_valid():
            log_activity(
                request,
                action=ActivityLog.Action.FORECAST,
                module="Pronóstico",
                description="Intentó generar un pronóstico con datos inválidos.",
                successful=False,
                metadata={"errors": serializer.errors},
            )
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        zone = serializer.validated_data["zona"]
        target_date = serializer.validated_data["fecha"]
        if not request.user.is_staff:
            profile = getattr(request.user, "operator_profile", None)
            if not profile or profile.zone_id != zone.pk:
                log_activity(
                    request,
                    action=ActivityLog.Action.FORECAST,
                    module="Pronóstico",
                    description="Intentó generar un pronóstico fuera de su región asignada.",
                    successful=False,
                    metadata={"zone": zone.name},
                )
                return Response(
                    {"detalle": "Solo puedes generar pronósticos para tu región asignada."},
                    status=status.HTTP_403_FORBIDDEN,
                )
        try:
            if manual_mode:
                values = {
                    key: value
                    for key, value in serializer.validated_data.items()
                    if key not in ("modo", "zona")
                }
                values["zona"] = zone.name
                provenance = {
                    "clima": "captura_manual",
                    "telemetria": "captura_manual",
                    "incidencias": ["captura_manual"],
                    "operador": "captura_manual",
                }
            else:
                values, provenance = build_automatic_features(zone, target_date)
            service = get_prediction_service()
            result = service.predict(values)
        except ModelArtifactError as error:
            log_activity(
                request,
                action=ActivityLog.Action.FORECAST,
                module="Pronóstico",
                description="El pronóstico no se generó porque el modelo no está disponible.",
                successful=False,
            )
            return Response(
                {"detalle": str(error)},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        except InsufficientHistoryError as error:
            log_activity(
                request,
                action=ActivityLog.Action.FORECAST,
                module="Pronóstico",
                description=f"No se generó el pronóstico para {zone.name}: historial insuficiente.",
                successful=False,
                metadata={"zone": zone.name, "target_date": target_date.isoformat()},
            )
            return Response(
                {"detalle": str(error)}, status=status.HTTP_422_UNPROCESSABLE_ENTITY
            )

        interval = result["intervalo_aproximado_95_m3"]
        serializable_features = {
            key: value.isoformat() if hasattr(value, "isoformat") else value
            for key, value in values.items()
        }
        forecast = DemandForecast.objects.create(
            created_by=request.user,
            zone=zone,
            target_date=target_date,
            predicted_demand_m3=result["demanda_predicha_m3"],
            lower_bound_m3=interval["inferior"],
            upper_bound_m3=interval["superior"],
            demand_pressure=result["presion_demanda"],
            model_version=str(service.metadata.get("artefacto_plataforma", "local"))[:80],
            feature_snapshot=serializable_features,
            provenance=provenance,
        )
        result["pronostico_id"] = forecast.pk
        result["modo_captura"] = "manual" if manual_mode else "automatico"
        result["variables_utilizadas"] = {
            "temperatura_c": values["temperatura_c"],
            "precipitacion_mm": values["precipitacion_mm"],
            "humedad_pct": values["humedad_pct"],
            "nivel_tanque_pct": values["nivel_tanque_pct"],
            "horas_suministro": values["horas_suministro"],
            "reportes_ultimos_7_dias": values["reportes_fuga"]
            + values["reportes_sin_agua"],
            "promedio_consumo_7_dias_m3": values["promedio_consumo_7_dias_m3"],
        }
        result["variables_automaticas"] = result["variables_utilizadas"]
        result["procedencia"] = provenance
        log_activity(
            request,
            action=ActivityLog.Action.FORECAST,
            module="Pronóstico",
            description=(
                f"Generó el pronóstico #{forecast.pk} para {zone.name} "
                f"en modo {'manual' if manual_mode else 'automático'}."
            ),
            metadata={
                "forecast_id": forecast.pk,
                "zone": zone.name,
                "target_date": target_date.isoformat(),
                "mode": "manual" if manual_mode else "automatico",
            },
        )
        return Response(result, status=status.HTTP_200_OK)
