"""Emisión y validación de tokens JWT.

ms-usuarios es el único servicio que *emite* tokens.  Los demás
microservicios solo los *validan* con el mismo secreto compartido
(variable de entorno JWT_SECRET).
"""

from datetime import timedelta

import jwt
from django.conf import settings
from django.contrib.auth import get_user_model
from django.utils import timezone
from rest_framework import exceptions
from rest_framework.authentication import BaseAuthentication, get_authorization_header
from rest_framework.permissions import BasePermission

ALGORITHM = "HS256"


def user_role(user):
    return "jefe" if user.is_staff else "trabajador"


def issue_token(user):
    profile = getattr(user, "operator_profile", None)
    now = timezone.now()
    expires = now + timedelta(minutes=settings.JWT_LIFETIME_MINUTES)
    claims = {
        "sub": str(user.pk),
        "email": user.email or user.username,
        "name": user.get_full_name() or user.username,
        "role": user_role(user),
        "zone": profile.zone_code if profile and profile.zone_code else None,
        "zone_name": profile.zone_name if profile and profile.zone_name else None,
        "iss": settings.JWT_ISSUER,
        "iat": int(now.timestamp()),
        "exp": int(expires.timestamp()),
    }
    return jwt.encode(claims, settings.JWT_SECRET, algorithm=ALGORITHM), expires


def decode_token(raw_token):
    return jwt.decode(
        raw_token,
        settings.JWT_SECRET,
        algorithms=[ALGORITHM],
        issuer=settings.JWT_ISSUER,
        options={"require": ["exp", "sub", "iss"]},
    )


class DatabaseJWTAuthentication(BaseAuthentication):
    """Valida el token y además comprueba en la base que la cuenta siga activa.

    Así, cuando el jefe bloquea a un trabajador, el bloqueo es inmediato.
    """

    def authenticate(self, request):
        header = get_authorization_header(request).split()
        if not header or header[0].lower() != b"bearer":
            return None
        if len(header) != 2:
            raise exceptions.AuthenticationFailed("Encabezado Authorization inválido.")
        raw_token = header[1].decode("utf-8")
        try:
            claims = decode_token(raw_token)
        except jwt.PyJWTError as error:
            raise exceptions.AuthenticationFailed("Token inválido o expirado.") from error
        user = (
            get_user_model()
            .objects.select_related("operator_profile", "whatsapp_contact")
            .filter(pk=claims["sub"], is_active=True)
            .first()
        )
        if user is None:
            raise exceptions.AuthenticationFailed("La cuenta no existe o está bloqueada.")
        return user, raw_token

    def authenticate_header(self, request):
        return "Bearer"


class IsBoss(BasePermission):
    message = "Esta función es exclusiva del rol jefe."

    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and request.user.is_staff)
