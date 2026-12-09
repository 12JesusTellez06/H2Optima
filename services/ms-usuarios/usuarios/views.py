from django.contrib.auth import authenticate, get_user_model
from django.contrib.auth.models import Group, update_last_login
from django.db import connection, transaction
from django.db.models import Count, Max, Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .activity import log_activity
from .clients import ServiceUnavailable, fetch_zone
from .credentials import generate_initial_password, generate_unique_email
from .models import ActivityLog, OperatorProfile, WhatsAppContact
from .security import IsBoss, issue_token
from .serializers import (
    ActivityCreateSerializer,
    LoginSerializer,
    WhatsAppSerializer,
    WorkerCreateSerializer,
    WorkerUpdateSerializer,
    serialize_activity,
    serialize_user,
)


class HealthView(APIView):
    authentication_classes = ()
    permission_classes = (AllowAny,)

    def get(self, request):
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
        return Response({"status": "ok", "service": "ms-usuarios"})


# --------------------------------------------------------------------------- acceso


class LoginView(APIView):
    authentication_classes = ()
    permission_classes = (AllowAny,)

    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        user = authenticate(request, username=data["email"], password=data["password"])
        if user is None:
            return Response(
                {"detalle": "Correo o contraseña incorrectos, o la cuenta está bloqueada."},
                status=status.HTTP_401_UNAUTHORIZED,
            )
        if data["rol"] == "jefe" and not user.is_staff:
            log_activity(
                request,
                user=user,
                action=ActivityLog.Action.LOGIN,
                module="Acceso",
                description="Intento de acceso al panel de jefe sin permisos.",
                successful=False,
            )
            return Response(
                {"detalle": "Esta cuenta pertenece a un trabajador. Usa el acceso de Trabajador."},
                status=status.HTTP_403_FORBIDDEN,
            )

        update_last_login(None, user)
        token, expires = issue_token(user)
        role_label = "jefe" if data["rol"] == "jefe" else "trabajador"
        log_activity(
            request,
            user=user,
            action=ActivityLog.Action.LOGIN,
            module="Acceso",
            description=f"Inicio de sesión como {role_label}.",
        )
        return Response(
            {
                "token": token,
                "expira": expires.isoformat(),
                "usuario": serialize_user(user),
                "destino": "jefatura" if data["rol"] == "jefe" else "pronostico",
            }
        )


class LogoutView(APIView):
    def post(self, request):
        log_activity(
            request,
            action=ActivityLog.Action.LOGOUT,
            module="Acceso",
            description="Cierre de sesión.",
        )
        return Response({"detalle": "Sesión cerrada."})


def save_whatsapp(user, number):
    if number:
        WhatsAppContact.objects.update_or_create(user=user, defaults={"number": number})
    else:
        WhatsAppContact.objects.filter(user=user).delete()


class MeView(APIView):
    def get(self, request):
        return Response(serialize_user(request.user))

    def patch(self, request):
        """El usuario actualiza su propio número de WhatsApp."""
        serializer = WhatsAppSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        save_whatsapp(request.user, serializer.validated_data["whatsapp"])
        log_activity(
            request,
            action=ActivityLog.Action.PROFILE_UPDATED,
            module="WhatsApp",
            description="Actualizó su número de WhatsApp.",
        )
        user = get_user_model().objects.select_related("whatsapp_contact").get(pk=request.user.pk)
        return Response(serialize_user(user))


class MyBossContactView(APIView):
    """¿A qué jefe le manda su reporte este trabajador?

    Primero el jefe que creó su cuenta; si no tiene WhatsApp, cualquier jefe
    activo que sí lo tenga.
    """

    def get(self, request):
        bosses = (
            get_user_model()
            .objects.filter(is_staff=True, is_active=True)
            .exclude(whatsapp_contact=None)
            .select_related("whatsapp_contact")
            .order_by("pk")
        )
        profile = getattr(request.user, "operator_profile", None)
        boss = None
        if profile and profile.created_by_id:
            boss = bosses.filter(pk=profile.created_by_id).first()
        boss = boss or bosses.first()
        if boss is None:
            return Response(
                {"detalle": "Ningún jefe ha registrado su WhatsApp todavía."},
                status=status.HTTP_404_NOT_FOUND,
            )
        return Response(
            {
                "id": boss.pk,
                "nombre_completo": boss.get_full_name() or boss.username,
                "whatsapp": boss.whatsapp_contact.number,
            }
        )


class RefreshTokenView(APIView):
    """Emite un token nuevo con los datos actuales (por ejemplo, tras cambiar de región)."""

    def post(self, request):
        token, expires = issue_token(request.user)
        return Response(
            {"token": token, "expira": expires.isoformat(), "usuario": serialize_user(request.user)}
        )


# --------------------------------------------------------------------------- jefatura


def worker_queryset():
    return (
        get_user_model()
        .objects.filter(is_staff=False, is_superuser=False)
        .select_related("operator_profile", "whatsapp_contact")
        .annotate(
            activity_count=Count("h2optima_activity", distinct=True),
            last_activity_at=Max("h2optima_activity__created_at"),
        )
        .order_by("first_name", "last_name")
    )


def _resolve_zone(code, token):
    """Devuelve (zona, respuesta_de_error)."""
    try:
        zone = fetch_zone(code, token)
    except ServiceUnavailable as error:
        return None, Response({"detalle": str(error)}, status=status.HTTP_503_SERVICE_UNAVAILABLE)
    if zone is None:
        return None, Response(
            {"zona": ["La región indicada no existe en ms-zonas."]},
            status=status.HTTP_400_BAD_REQUEST,
        )
    return zone, None


class SummaryView(APIView):
    permission_classes = (IsBoss,)

    def get(self, request):
        workers = get_user_model().objects.filter(is_staff=False, is_superuser=False)
        today = timezone.localdate()
        return Response(
            {
                "trabajadores": workers.count(),
                "activos": workers.filter(is_active=True).count(),
                "actividad_hoy": ActivityLog.objects.filter(created_at__date=today).count(),
            }
        )


class WorkerListCreateView(APIView):
    permission_classes = (IsBoss,)

    def get(self, request):
        workers = worker_queryset()
        search = request.query_params.get("buscar", "").strip()
        if search:
            workers = workers.filter(
                Q(first_name__icontains=search)
                | Q(last_name__icontains=search)
                | Q(email__icontains=search)
                | Q(operator_profile__zone_name__icontains=search)
                | Q(operator_profile__zone_code__icontains=search)
            )
        limit = request.query_params.get("limite")
        if limit and limit.isdigit():
            workers = workers[: int(limit)]
        return Response([serialize_user(worker) for worker in workers])

    def post(self, request):
        serializer = WorkerCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        zone, error = _resolve_zone(data["zona"], request.auth)
        if error:
            return error

        email = generate_unique_email(
            data["nombres"], data["apellido_paterno"], data["apellido_materno"]
        )
        password = generate_initial_password(data["apellido_paterno"])
        with transaction.atomic():
            worker = get_user_model().objects.create_user(
                username=email,
                email=email,
                password=password,
                first_name=data["nombres"],
                last_name=f"{data['apellido_paterno']} {data['apellido_materno']}".strip(),
            )
            group, _ = Group.objects.get_or_create(name="Operadores H2Optima")
            worker.groups.add(group)
            OperatorProfile.objects.create(
                user=worker,
                paternal_surname=data["apellido_paterno"],
                maternal_surname=data["apellido_materno"],
                zone_code=zone["codigo"],
                zone_name=zone["nombre"],
                created_by=request.user,
            )
            save_whatsapp(worker, data.get("whatsapp", ""))
        log_activity(
            request,
            action=ActivityLog.Action.USER_CREATED,
            module="Control de personal",
            description=f"Creó la cuenta de {worker.get_full_name()}.",
            metadata={"worker_id": worker.pk, "worker_email": email, "zone": zone["nombre"]},
        )
        worker = get_object_or_404(worker_queryset(), pk=worker.pk)
        return Response(
            {
                "trabajador": serialize_user(worker),
                "credenciales": {"email": email, "password": password},
            },
            status=status.HTTP_201_CREATED,
        )


class WorkerDetailView(APIView):
    permission_classes = (IsBoss,)

    def get(self, request, pk):
        return Response(serialize_user(get_object_or_404(worker_queryset(), pk=pk)))

    def patch(self, request, pk):
        worker = get_object_or_404(worker_queryset(), pk=pk)
        serializer = WorkerUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        zone, error = _resolve_zone(data["zona"], request.auth)
        if error:
            return error

        paternal = data["apellido_paterno"]
        maternal = data.get("apellido_materno", "")
        worker.first_name = data["nombres"]
        worker.last_name = f"{paternal} {maternal}".strip()
        worker.save(update_fields=("first_name", "last_name"))
        profile, _ = OperatorProfile.objects.get_or_create(
            user=worker, defaults={"paternal_surname": paternal}
        )
        profile.paternal_surname = paternal
        profile.maternal_surname = maternal
        profile.zone_code = zone["codigo"]
        profile.zone_name = zone["nombre"]
        profile.save()
        if "whatsapp" in data:
            save_whatsapp(worker, data["whatsapp"])
        log_activity(
            request,
            action=ActivityLog.Action.PROFILE_UPDATED,
            module="Control de personal",
            description=f"Actualizó el perfil de {worker.get_full_name()}.",
            metadata={"worker_id": worker.pk, "zone": zone["nombre"]},
        )
        return Response(serialize_user(get_object_or_404(worker_queryset(), pk=pk)))


class WorkerWhatsAppView(APIView):
    """El jefe registra o cambia solo el número de WhatsApp de un trabajador."""

    permission_classes = (IsBoss,)

    def patch(self, request, pk):
        worker = get_object_or_404(worker_queryset(), pk=pk)
        serializer = WhatsAppSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        save_whatsapp(worker, serializer.validated_data["whatsapp"])
        log_activity(
            request,
            action=ActivityLog.Action.PROFILE_UPDATED,
            module="WhatsApp",
            description=f"Registró el WhatsApp de {worker.get_full_name()}.",
            metadata={"worker_id": worker.pk},
        )
        return Response(serialize_user(get_object_or_404(worker_queryset(), pk=pk)))


class WorkerStatusView(APIView):
    permission_classes = (IsBoss,)

    def post(self, request, pk):
        worker = get_object_or_404(worker_queryset(), pk=pk)
        requested = request.data.get("activo")
        worker.is_active = (not worker.is_active) if requested is None else bool(requested)
        worker.save(update_fields=("is_active",))
        state = "activó" if worker.is_active else "bloqueó"
        log_activity(
            request,
            action=ActivityLog.Action.STATUS_CHANGED,
            module="Control de personal",
            description=f"{state.capitalize()} la cuenta de {worker.get_full_name()}.",
            metadata={"worker_id": worker.pk, "active": worker.is_active},
        )
        return Response(serialize_user(get_object_or_404(worker_queryset(), pk=pk)))


class WorkerPasswordView(APIView):
    permission_classes = (IsBoss,)

    def post(self, request, pk):
        worker = get_object_or_404(worker_queryset(), pk=pk)
        profile = getattr(worker, "operator_profile", None)
        surname = profile.paternal_surname if profile else worker.last_name.split(" ")[0]
        password = generate_initial_password(surname or "Temporal")
        worker.set_password(password)
        worker.save(update_fields=("password",))
        log_activity(
            request,
            action=ActivityLog.Action.PASSWORD_RESET,
            module="Control de personal",
            description=f"Restableció la contraseña de {worker.get_full_name()}.",
            metadata={"worker_id": worker.pk},
        )
        return Response({"email": worker.email, "password": password})


# --------------------------------------------------------------------------- bitácora


class ActivityView(APIView):
    def get_permissions(self):
        if self.request.method == "GET":
            return (IsBoss(),)
        return (IsAuthenticated(),)

    def get(self, request):
        activities = ActivityLog.objects.select_related("user")
        user_id = request.query_params.get("usuario")
        if user_id and user_id.isdigit():
            activities = activities.filter(user_id=int(user_id))
        limit = request.query_params.get("limite", "200")
        limit = min(int(limit), 1000) if limit.isdigit() else 200
        return Response([serialize_activity(item) for item in activities[:limit]])

    def post(self, request):
        """Otros microservicios registran aquí acciones del usuario del token."""
        serializer = ActivityCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        activity = log_activity(
            request,
            action=data["accion"],
            module=data["modulo"],
            description=data["descripcion"],
            successful=data["exitoso"],
            metadata=data["metadatos"],
            source_service=data["servicio"],
        )
        return Response(serialize_activity(activity), status=status.HTTP_201_CREATED)
