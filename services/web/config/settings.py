"""Configuración del servicio web (portal).

El portal no tiene base de datos propia: muestra las páginas y consulta a los
microservicios por HTTP.  La sesión del navegador se guarda en una cookie
firmada que contiene el token JWT emitido por ms-usuarios.
"""

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
FRONTEND_DIR = BASE_DIR / "frontend"


def env_list(name, default):
    return [item.strip() for item in os.environ.get(name, default).split(",") if item.strip()]


SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "unsafe-development-key")
DEBUG = os.environ.get("DJANGO_DEBUG", "False").lower() == "true"
ALLOWED_HOSTS = env_list("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1,[::1],web,gateway")
CSRF_TRUSTED_ORIGINS = env_list(
    "CSRF_TRUSTED_ORIGINS",
    "http://localhost:8080,http://127.0.0.1:8080,http://[::1]:8080",
)

INSTALLED_APPS = [
    "django.contrib.staticfiles",
    "portal",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "portal.slots.AccountSlotMiddleware",
    "portal.slots.SlotSessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "portal.middleware.ServiceUnavailableMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [FRONTEND_DIR / "templates"],
        "APP_DIRS": False,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.template.context_processors.csrf",
                "portal.context_processors.current_user",
                "portal.context_processors.assets",
                "portal.context_processors.account_slots",
            ],
        },
    }
]

# Sin base de datos: cada microservicio tiene la suya.
DATABASES = {}
SESSION_ENGINE = "django.contrib.sessions.backends.signed_cookies"
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
# Cada inicio de sesión vive en su propia "ventana" (/c/N/): abrir otra cuenta
# nunca cierra la de otra pestaña.  Ver portal/slots.py.
H2O_SESION_POR_VENTANA = os.environ.get("H2O_SESION_POR_VENTANA", "true").lower() == "true"
SESSION_COOKIE_AGE = int(os.environ.get("JWT_LIFETIME_MINUTES", "480")) * 60

# Publicado en internet detrás de un proxy https (Render): confiar en el
# encabezado X-Forwarded-Proto y mandar las cookies solo por https.
if os.environ.get("BEHIND_HTTPS_PROXY", "").lower() == "true":
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True

LANGUAGE_CODE = "es-mx"
TIME_ZONE = os.environ.get("TIME_ZONE", "America/Mexico_City")
USE_I18N = True
USE_TZ = True

STATIC_URL = "/static/"
STATICFILES_DIRS = [FRONTEND_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"

LOGIN_URL = "accounts:access"

# Microservicios (nombres de los contenedores dentro de la red de Docker).
USUARIOS_URL = os.environ.get("USUARIOS_URL", "http://ms-usuarios:8000")
ZONAS_URL = os.environ.get("ZONAS_URL", "http://ms-zonas:8000")
PRONOSTICOS_URL = os.environ.get("PRONOSTICOS_URL", "http://ms-pronosticos:8000")
NOTIFICACIONES_URL = os.environ.get("NOTIFICACIONES_URL", "http://ms-notificaciones:8000")
SERVICE_TIMEOUT_SECONDS = float(os.environ.get("SERVICE_TIMEOUT_SECONDS", "15"))

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "root": {"handlers": ["console"], "level": "INFO"},
}
