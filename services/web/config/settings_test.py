"""Pruebas del portal: sin red, los microservicios se simulan."""

from .settings import *

STORAGES = {
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
}

# Las pruebas de siempre usan la sesión principal (/); las de ventanas
# independientes lo activan con override_settings.
H2O_SESION_POR_VENTANA = False
