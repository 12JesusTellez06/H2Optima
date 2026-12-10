from datetime import timedelta

from django.db import connection
from django.db.models import Q
from django.http import HttpResponse
from django.utils import timezone
from django.utils.dateparse import parse_date
from rest_framework import serializers, status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from . import clients, texts, waha
from .models import Message
from .security import IsBoss


def client_ip(request):
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR", "")
    return forwarded.split(",")[0].strip() if forwarded else request.META.get("REMOTE_ADDR")


def service_error_response(error):
    if isinstance(error, clients.ServiceUnavailable):
        return Response({"detalle": str(error)}, status=status.HTTP_503_SERVICE_UNAVAILABLE)
    return Response(error.data, status=error.status_code)


def serialize_message(message):
    return {
        "id": message.pk,
        "tipo": message.kind,
        "tipo_display": message.get_kind_display(),
        "remitente": {
            "id": message.sender_id,
            "nombre_completo": message.sender_name,
            "rol": message.sender_role,
        },
        "destinatario": {
            "id": message.recipient_id,
            "nombre_completo": message.recipient_name,
            "whatsapp": message.phone,
        },
        "zona": (
            {"codigo": message.zone_code, "nombre": message.zone_name}
            if message.zone_code
            else None
        ),
        "texto": message.text,
        "estado": message.status,
        "estado_display": message.get_status_display(),
        "error": message.error,
        "creado": message.created_at.isoformat(),
    }


def deliver(message):
    """Envía el mensaje por WAHA (o lo simula) y guarda el resultado."""
    if waha.is_simulated():
        message.status = Message.Status.SIMULATED
    else:
        try:
            message.whatsapp_id = waha.send_text(message.phone, message.text)[:120]
            message.status = Message.Status.SENT
        except waha.WhatsAppError as error:
            message.status = Message.Status.FAILED
            message.error = str(error)[:300]
    message.save()
    return message


def delivery_response(message):
    data = serialize_message(message)
    if message.status == Message.Status.FAILED:
        return Response(
            {"detalle": f"No se pudo enviar el WhatsApp: {message.error}", "mensaje": data},
            status=status.HTTP_502_BAD_GATEWAY,
        )
    return Response({"mensaje": data}, status=status.HTTP_201_CREATED)


class HealthView(APIView):
    authentication_classes = ()
    permission_classes = (AllowAny,)

    def get(self, request):
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
        return Response({"status": "ok", "service": "ms-notificaciones"})


# --------------------------------------------------------------------------- trabajador → jefe


class ReportSerializer(serializers.Serializer):
    comentario = serializers.CharField(max_length=500, required=False, allow_blank=True)
    # Vacío = todos los tandeos de hoy; con número = solo ese folio.
    folio = serializers.IntegerField(min_value=1, required=False, allow_null=True)


class ForecastNotFound(Exception):
    """El folio elegido no es del trabajador o no se generó hoy."""


def forecast_choice(item):
    """Lo que la pantalla necesita para elegir un tandeo."""
    plan = (item.get("procedencia") or {}).get("valvula") or {}
    return {
        "id": item["id"],
        "zona": item["zona"],
        "fecha_objetivo": item["fecha_objetivo"],
        "demanda_m3": item["demanda_m3"],
        "presion": item["presion"],
        "modo": item.get("modo"),
        "llave": texts.valve_time(item),
        "llave_minutos": plan.get("minutos"),
        "creado": item.get("creado"),
    }


def build_daily_report(token, comment="", folio=None):
    """Reúne datos de ms-usuarios y ms-pronosticos y redacta el reporte.

    Sin folio se reportan todos los tandeos de hoy; con folio, solo ese.
    """
    worker = clients.me(token)
    forecasts = clients.my_forecasts_today(token)
    selected = forecasts
    if folio:
        selected = [item for item in forecasts if item["id"] == folio]
        if not selected:
            raise ForecastNotFound()
    try:
        boss = clients.my_boss(token)
        boss_error = None
    except clients.ServiceError as error:
        boss, boss_error = None, error.data.get("detalle", "No se encontró a tu jefe.")
    text = texts.daily_report(
        worker=worker,
        forecasts=selected,
        today=timezone.localdate(),
        comment=comment,
        single=bool(folio),
        total_today=len(forecasts),
    )
    return worker, forecasts, selected, boss, boss_error, text


FOLIO_NOT_FOUND = {"detalle": "Ese folio no es tuyo o no se generó hoy. Elige otro tandeo."}


class DailyReportPreviewView(APIView):
    def get(self, request):
        folio = request.query_params.get("folio") or None
        if folio is not None and not str(folio).isdigit():
            return Response(FOLIO_NOT_FOUND, status=status.HTTP_400_BAD_REQUEST)
        try:
            _worker, forecasts, _selected, boss, boss_error, text = build_daily_report(
                request.auth,
                request.query_params.get("comentario", ""),
                int(folio) if folio else None,
            )
        except ForecastNotFound:
            return Response(FOLIO_NOT_FOUND, status=status.HTTP_404_NOT_FOUND)
        except (clients.ServiceUnavailable, clients.ServiceError) as error:
            return service_error_response(error)
        return Response(
            {
                "texto": text,
                "pronosticos_hoy": len(forecasts),
                "pronosticos": [
                    forecast_choice(item)
                    for item in sorted(forecasts, key=lambda forecast: forecast["id"])
                ],
                "seleccion": int(folio) if folio else "todos",
                "jefe": boss,
                "aviso_jefe": boss_error,
                "whatsapp": waha.session_status()["estado"],
            }
        )


class DailyReportView(APIView):
    def post(self, request):
        serializer = ReportSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        comment = serializer.validated_data.get("comentario", "").strip()
        folio = serializer.validated_data.get("folio")
        try:
            worker, _forecasts, forecasts, boss, boss_error, text = build_daily_report(
                request.auth, comment, folio
            )
        except ForecastNotFound:
            return Response(FOLIO_NOT_FOUND, status=status.HTTP_404_NOT_FOUND)
        except (clients.ServiceUnavailable, clients.ServiceError) as error:
            return service_error_response(error)
        if boss is None:
            return Response({"detalle": boss_error}, status=status.HTTP_409_CONFLICT)

        message = deliver(
            Message(
                kind=Message.Kind.DAILY_REPORT,
                sender_id=request.user.id,
                sender_name=worker["nombre_completo"],
                sender_role=request.user.role,
                recipient_id=boss["id"],
                recipient_name=boss["nombre_completo"],
                phone=boss["whatsapp"],
                zone_code=(worker.get("zona") or {}).get("codigo", ""),
                zone_name=(worker.get("zona") or {}).get("nombre", ""),
                text=text,
            )
        )
        clients.record_activity(
            request.auth,
            client_ip=client_ip(request),
            description=(
                f"Envió su reporte de hoy a {boss['nombre_completo']} "
                + (f"(solo el folio #{folio})" if folio else f"({len(forecasts)} tandeos)")
                + f" · {message.get_status_display()}."
            ),
            successful=message.status != Message.Status.FAILED,
            metadata={"message_id": message.pk, "forecasts": [item["id"] for item in forecasts]},
        )
        return delivery_response(message)


# --------------------------------------------------------------------------- jefe → trabajador


class ZoneOfTheDaySerializer(serializers.Serializer):
    trabajador = serializers.IntegerField(min_value=1)
    zona = serializers.CharField(max_length=16)
    fecha = serializers.DateField(required=False)
    nota = serializers.CharField(max_length=500, required=False, allow_blank=True)


class ZoneOfTheDayView(APIView):
    permission_classes = (IsBoss,)

    def post(self, request):
        serializer = ZoneOfTheDaySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        try:
            worker = clients.worker(data["trabajador"], request.auth)
            zone = clients.zone(data["zona"], request.auth)
        except clients.ServiceError as error:
            if error.status_code == 404:
                return Response(
                    {"detalle": "El trabajador o la zona no existen."},
                    status=status.HTTP_404_NOT_FOUND,
                )
            return service_error_response(error)
        except clients.ServiceUnavailable as error:
            return service_error_response(error)
        if not worker.get("whatsapp"):
            return Response(
                {"detalle": f"{worker['nombre_completo']} no tiene WhatsApp registrado."},
                status=status.HTTP_409_CONFLICT,
            )

        day = data.get("fecha") or timezone.localdate()
        text = texts.zone_of_the_day(
            worker=worker,
            zone=zone,
            boss_name=request.user.name,
            day=day,
            note=data.get("nota", "").strip(),
        )
        message = deliver(
            Message(
                kind=Message.Kind.ZONE_ASSIGNMENT,
                sender_id=request.user.id,
                sender_name=request.user.name,
                sender_role=request.user.role,
                recipient_id=worker["id"],
                recipient_name=worker["nombre_completo"],
                phone=worker["whatsapp"],
                zone_code=zone["codigo"],
                zone_name=zone["nombre"],
                text=text,
            )
        )
        clients.record_activity(
            request.auth,
            client_ip=client_ip(request),
            description=(
                f"Avisó a {worker['nombre_completo']} que le toca {zone['nombre']} "
                f"· {message.get_status_display()}."
            ),
            successful=message.status != Message.Status.FAILED,
            metadata={"message_id": message.pk, "worker_id": worker["id"], "zone": zone["codigo"]},
        )
        return delivery_response(message)


class DirectMessageSerializer(serializers.Serializer):
    trabajador = serializers.IntegerField(min_value=1)
    texto = serializers.CharField(max_length=1000)


class DirectMessageView(APIView):
    """El jefe escribe un mensaje libre al WhatsApp registrado del trabajador."""

    permission_classes = (IsBoss,)

    def post(self, request):
        serializer = DirectMessageSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        try:
            worker = clients.worker(data["trabajador"], request.auth)
        except clients.ServiceError as error:
            if error.status_code == 404:
                return Response({"detalle": "El trabajador no existe."}, status=404)
            return service_error_response(error)
        except clients.ServiceUnavailable as error:
            return service_error_response(error)
        if not worker.get("whatsapp"):
            return Response(
                {"detalle": f"{worker['nombre_completo']} no tiene WhatsApp registrado."},
                status=status.HTTP_409_CONFLICT,
            )
        zone = worker.get("zona") or {}
        message = deliver(
            Message(
                kind=Message.Kind.DIRECT,
                sender_id=request.user.id,
                sender_name=request.user.name,
                sender_role=request.user.role,
                recipient_id=worker["id"],
                recipient_name=worker["nombre_completo"],
                phone=worker["whatsapp"],
                zone_code=zone.get("codigo", ""),
                zone_name=zone.get("nombre", ""),
                text=texts.direct_message(
                    worker=worker, boss_name=request.user.name, text=data["texto"].strip()
                ),
            )
        )
        clients.record_activity(
            request.auth,
            client_ip=client_ip(request),
            description=(
                f"Envió un mensaje a {worker['nombre_completo']} · {message.get_status_display()}."
            ),
            successful=message.status != Message.Status.FAILED,
            metadata={"message_id": message.pk, "worker_id": worker["id"]},
        )
        return delivery_response(message)


# --------------------------------------------------------------------------- historial


class MessageListView(APIView):
    """Jefe: todos (filtro ?usuario=). Trabajador: solo los suyos."""

    def get(self, request):
        messages = Message.objects.all()
        user_id = request.query_params.get("usuario")
        if not request.user.is_boss:
            user_id = str(request.user.id)
        if user_id:
            if not user_id.isdigit():
                return Response({"usuario": ["Debe ser numérico."]}, status=400)
            messages = messages.filter(Q(sender_id=user_id) | Q(recipient_id=user_id))
        if request.query_params.get("alcance") == "hoy":
            messages = messages.filter(created_at__date=timezone.localdate())
        since = parse_date(request.query_params.get("desde", "") or "")
        if since:
            messages = messages.filter(created_at__date__gte=since)
        return Response([serialize_message(item) for item in messages[:300]])


class SummaryView(APIView):
    permission_classes = (IsBoss,)

    def get(self, request):
        today = timezone.localdate()
        todays = Message.objects.filter(created_at__date=today)
        reports = todays.filter(kind=Message.Kind.DAILY_REPORT).exclude(
            status=Message.Status.FAILED
        )
        return Response(
            {
                "mensajes_hoy": todays.count(),
                "reportes_hoy": reports.count(),
                "trabajadores_con_reporte_hoy": sorted(
                    set(reports.values_list("sender_id", flat=True))
                ),
                "ultimos_7_dias": Message.objects.filter(
                    created_at__date__gte=today - timedelta(days=6)
                ).count(),
            }
        )


# --------------------------------------------------------------------------- sesión de WhatsApp


class WhatsAppStatusView(APIView):
    permission_classes = (IsBoss,)

    def get(self, request):
        return Response(
            {**waha.session_status(), "modo": "simulado" if waha.is_simulated() else "waha"}
        )


class WhatsAppStartView(APIView):
    permission_classes = (IsBoss,)

    def post(self, request):
        try:
            return Response(waha.start_session())
        except waha.WhatsAppError as error:
            return Response({"detalle": str(error)}, status=status.HTTP_502_BAD_GATEWAY)


class WhatsAppQRView(APIView):
    permission_classes = (IsBoss,)

    def get(self, request):
        try:
            image = waha.qr_image()
        except waha.WhatsAppError as error:
            return Response({"detalle": str(error)}, status=status.HTTP_409_CONFLICT)
        return HttpResponse(image, content_type="image/png")


class WhatsAppLogoutView(APIView):
    permission_classes = (IsBoss,)

    def post(self, request):
        try:
            return Response(waha.logout())
        except waha.WhatsAppError as error:
            return Response({"detalle": str(error)}, status=status.HTTP_502_BAD_GATEWAY)
