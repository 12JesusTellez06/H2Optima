"""Configuración del microservicio ms-zonas.

Responsable de: catálogo de colonias de Jiquilpan, telemetría diaria,
incidencias, clima (Open-Meteo) y cálculo automático de variables.
"""

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
SERVICE_NAME = "ms-zonas"


def env_list(name, default):
    return [item.strip() for item in os.environ.get(name, default).split(",") if item.strip()]


SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "unsafe-development-key")
DEBUG = os.environ.get("DJANGO_DEBUG", "False").lower() == "true"
ALLOWED_HOSTS = env_list(
    "DJANGO_ALLOWED_HOSTS", f"localhost,127.0.0.1,[::1],{SERVICE_NAME},gateway"
)

INSTALLED_APPS = [
    "django.contrib.contenttypes",
    "rest_framework",
    "zonas",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.middleware.common.CommonMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
TEMPLATES = []

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": os.environ.get("DB_NAME", "h2o_zonas"),
        "USER": os.environ.get("DB_USER", "h2optima"),
        "PASSWORD": os.environ.get("DB_PASSWORD", "change-me"),
        "HOST": os.environ.get("DB_HOST", "postgres"),
        "PORT": os.environ.get("DB_PORT", "5432"),
        "CONN_MAX_AGE": 60,
    }
}

# Publicación sin PostgreSQL (por ejemplo en Render): cada servicio usa su
# propio archivo SQLite. En Docker Compose se sigue usando PostgreSQL.
if os.environ.get("DB_ENGINE", "").lower() == "sqlite":
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": os.environ.get("DB_SQLITE_PATH", str(BASE_DIR / "db.sqlite3")),
        }
    }

LANGUAGE_CODE = "es-mx"
TIME_ZONE = os.environ.get("TIME_ZONE", "America/Mexico_City")
USE_I18N = True
USE_TZ = True
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": ["zonas.security.JWTAuthentication"],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "UNAUTHENTICATED_USER": None,
}

# JWT emitido por ms-usuarios; este servicio solo lo valida.
JWT_SECRET = os.environ.get("JWT_SECRET", "unsafe-development-jwt-secret")
JWT_ISSUER = "ms-usuarios"

REST_FRAMEWORK["COERCE_DECIMAL_TO_STRING"] = False

# Clima automático (Open-Meteo) con respaldo climatológico.
WEATHER_TIMEOUT_SECONDS = float(os.environ.get("WEATHER_TIMEOUT_SECONDS", "5"))
WEATHER_ENABLED = os.environ.get("WEATHER_ENABLED", "True").lower() == "true"

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "root": {"handlers": ["console"], "level": "INFO"},
}
