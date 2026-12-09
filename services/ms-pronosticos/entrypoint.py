"""Arranque del contenedor.

1. Espera a que PostgreSQL acepte conexiones.
2. Aplica las migraciones de ESTE microservicio en SU base de datos.
3. Ejecuta comandos de preparación opcionales (STARTUP_COMMANDS).
4. Inicia gunicorn en el puerto 8000.

Se escribió en Python (no en .sh) para evitar problemas de saltos de línea
CRLF cuando el proyecto se edita en Windows.
"""

import os
import shlex
import subprocess
import sys
import time

import psycopg


def wait_for_database(attempts=60):
    params = {
        "dbname": os.environ.get("DB_NAME"),
        "user": os.environ.get("DB_USER"),
        "password": os.environ.get("DB_PASSWORD"),
        "host": os.environ.get("DB_HOST", "postgres"),
        "port": os.environ.get("DB_PORT", "5432"),
        "connect_timeout": 3,
    }
    for attempt in range(1, attempts + 1):
        try:
            with psycopg.connect(**params):
                print(f"[entrypoint] Base {params['dbname']} disponible.", flush=True)
                return
        except psycopg.OperationalError as error:
            print(
                f"[entrypoint] Esperando base de datos ({attempt}/{attempts}): {error}", flush=True
            )
            time.sleep(2)
    sys.exit("[entrypoint] La base de datos no respondió a tiempo.")


def run(command):
    print(f"[entrypoint] $ {' '.join(command)}", flush=True)
    subprocess.run(command, check=True)


def main():
    wait_for_database()
    run([sys.executable, "manage.py", "migrate", "--noinput"])
    for command in filter(None, os.environ.get("STARTUP_COMMANDS", "").split(";")):
        run([sys.executable, "manage.py", *shlex.split(command)])
    os.execvp(
        "gunicorn",
        [
            "gunicorn",
            "config.wsgi:application",
            "--bind",
            "0.0.0.0:8000",
            "--workers",
            os.environ.get("GUNICORN_WORKERS", "2"),
            "--timeout",
            "60",
            "--access-logfile",
            "-",
        ],
    )


if __name__ == "__main__":
    main()
