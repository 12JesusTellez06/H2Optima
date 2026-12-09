"""Genera tokens de prueba con el mismo formato que ms-usuarios."""

import time

import jwt
from django.conf import settings


def make_token(user_id=1, role="trabajador", zone="JIQ-CEN", name="Carlos Téllez"):
    now = int(time.time())
    claims = {
        "sub": str(user_id),
        "email": f"usuario{user_id}@jiquilpan.gob.mx",
        "name": name,
        "role": role,
        "zone": zone,
        "zone_name": "Centro" if zone == "JIQ-CEN" else zone,
        "iss": settings.JWT_ISSUER,
        "iat": now,
        "exp": now + 3600,
    }
    return jwt.encode(claims, settings.JWT_SECRET, algorithm="HS256")
