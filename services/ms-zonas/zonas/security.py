"""Validación de tokens JWT emitidos por ms-usuarios.

Este microservicio no tiene tabla de usuarios: confía en los datos firmados
dentro del token (id, nombre, rol y región asignada).
"""

import jwt
from django.conf import settings
from rest_framework import exceptions
from rest_framework.authentication import BaseAuthentication, get_authorization_header
from rest_framework.permissions import BasePermission

ALGORITHM = "HS256"


class TokenUser:
    """Usuario reconstruido a partir del token (sin consultar ninguna base)."""

    is_authenticated = True

    def __init__(self, claims, raw_token):
        self.id = int(claims["sub"])
        self.pk = self.id
        self.email = claims.get("email", "")
        self.name = claims.get("name", "")
        self.role = claims.get("role", "trabajador")
        self.zone = claims.get("zone")
        self.zone_name = claims.get("zone_name")
        self.token = raw_token

    @property
    def is_boss(self):
        return self.role == "jefe"

    def __str__(self):
        return self.name or self.email


class JWTAuthentication(BaseAuthentication):
    def authenticate(self, request):
        header = get_authorization_header(request).split()
        if not header or header[0].lower() != b"bearer":
            return None
        if len(header) != 2:
            raise exceptions.AuthenticationFailed("Encabezado Authorization inválido.")
        raw_token = header[1].decode("utf-8")
        try:
            claims = jwt.decode(
                raw_token,
                settings.JWT_SECRET,
                algorithms=[ALGORITHM],
                issuer=settings.JWT_ISSUER,
                options={"require": ["exp", "sub", "iss"]},
            )
        except jwt.PyJWTError as error:
            raise exceptions.AuthenticationFailed("Token inválido o expirado.") from error
        return TokenUser(claims, raw_token), raw_token

    def authenticate_header(self, request):
        return "Bearer"


class IsBoss(BasePermission):
    message = "Esta función es exclusiva del rol jefe."

    def has_permission(self, request, view):
        return bool(request.user and getattr(request.user, "is_boss", False))
