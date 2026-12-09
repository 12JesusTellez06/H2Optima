"""Pruebas aisladas: SQLite en memoria y hash rápido de contraseñas."""

from .settings import *

DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": ":memory:"}}
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
JWT_SECRET = "test-jwt-secret-con-longitud-suficiente-para-hs256"
