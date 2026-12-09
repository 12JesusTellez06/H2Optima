"""Pruebas del portal: sin red, los microservicios se simulan."""

from .settings import *

STORAGES = {
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
}
