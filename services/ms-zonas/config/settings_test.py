"""Pruebas aisladas: SQLite en memoria ."""

from .settings import *

DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": ":memory:"}}

JWT_SECRET = "test-jwt-secret-con-longitud-suficiente-para-hs256"
WEATHER_ENABLED = False
