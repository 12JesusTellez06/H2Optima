"""Configuración aislada para pruebas unitarias locales.

La aplicación de desarrollo y producción continúa usando PostgreSQL en Docker.
SQLite en memoria permite ejecutar la suite sin alterar los datos del proyecto.
"""

from .base import *

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": ":memory:",
    }
}

PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
