from rest_framework import serializers

from .credentials import NAME_PATTERN, normalize_whatsapp
from .models import ActivityLog
from .security import user_role


def _whatsapp_of(user):
    contact = getattr(user, "whatsapp_contact", None)
    return contact.number if contact else ""


def serialize_user(user):
    profile = getattr(user, "operator_profile", None)
    zone = None
    if profile and profile.zone_code:
        zone = {"codigo": profile.zone_code, "nombre": profile.zone_name}
    data = {
        "id": user.pk,
        "email": user.email or user.username,
        "nombres": user.first_name,
        "apellidos": user.last_name,
        "nombre_completo": user.get_full_name() or user.username,
        "apellido_paterno": profile.paternal_surname if profile else "",
        "apellido_materno": profile.maternal_surname if profile else "",
        "rol": user_role(user),
        "activo": user.is_active,
        "zona": zone,
        "whatsapp": _whatsapp_of(user),
        "ultimo_acceso": user.last_login.isoformat() if user.last_login else None,
    }
    if hasattr(user, "activity_count"):
        data["actividad_total"] = user.activity_count
        data["ultima_actividad"] = (
            user.last_activity_at.isoformat() if user.last_activity_at else None
        )
    return data


def serialize_activity(activity):
    user = activity.user
    return {
        "id": activity.pk,
        "usuario": (
            {
                "id": user.pk,
                "nombre_completo": user.get_full_name() or user.username,
                "email": user.email or user.username,
            }
            if user
            else None
        ),
        "accion": activity.action,
        "accion_display": activity.get_action_display(),
        "modulo": activity.module,
        "descripcion": activity.description,
        "exitoso": activity.successful,
        "metadatos": activity.metadata,
        "ip": activity.ip_address,
        "servicio": activity.source_service,
        "fecha": activity.created_at.isoformat(),
    }


class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(trim_whitespace=False)
    rol = serializers.ChoiceField(choices=("jefe", "trabajador"), default="trabajador")

    def validate_email(self, value):
        return value.strip().lower()


def _clean_person_name(value):
    value = value.strip()
    if value and not NAME_PATTERN.fullmatch(value):
        raise serializers.ValidationError("Usa únicamente letras, espacios, apóstrofos o guiones.")
    return value


def _clean_whatsapp(value):
    try:
        return normalize_whatsapp(value)
    except ValueError as error:
        raise serializers.ValidationError(str(error)) from error


class WhatsAppSerializer(serializers.Serializer):
    whatsapp = serializers.CharField(max_length=25, allow_blank=True)
    validate_whatsapp = staticmethod(_clean_whatsapp)


class WorkerCreateSerializer(serializers.Serializer):
    nombres = serializers.CharField(max_length=120)
    apellido_paterno = serializers.CharField(max_length=80)
    apellido_materno = serializers.CharField(max_length=80)
    zona = serializers.CharField(max_length=16, help_text="Clave de la región, p. ej. JIQ-CEN")
    whatsapp = serializers.CharField(max_length=25, required=False, allow_blank=True)

    validate_whatsapp = staticmethod(_clean_whatsapp)
    validate_nombres = staticmethod(_clean_person_name)
    validate_apellido_paterno = staticmethod(_clean_person_name)
    validate_apellido_materno = staticmethod(_clean_person_name)


class WorkerUpdateSerializer(WorkerCreateSerializer):
    apellido_materno = serializers.CharField(max_length=80, required=False, allow_blank=True)


class ActivityCreateSerializer(serializers.Serializer):
    accion = serializers.ChoiceField(choices=ActivityLog.Action.choices)
    modulo = serializers.CharField(max_length=60)
    descripcion = serializers.CharField(max_length=255)
    exitoso = serializers.BooleanField(default=True)
    metadatos = serializers.DictField(required=False, default=dict)
    servicio = serializers.CharField(max_length=40, required=False, default="desconocido")
