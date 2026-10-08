"""Migra H2Optima a la instalación local de PostgreSQL 18.

La contraseña administrativa se solicita de forma interactiva y nunca se
escribe en disco. El script conserva los datos actuales mediante una copia
temporal de Django y restaura `.env` si la migración falla.
"""

from __future__ import annotations

import getpass
import os
import re
import subprocess
import sys
import tempfile
from datetime import datetime
from pathlib import Path

import psycopg
from psycopg import sql

PROJECT_ROOT = Path(__file__).resolve().parents[1]
ENV_PATH = PROJECT_ROOT / ".env"
MANAGE_PATH = PROJECT_ROOT / "backend" / "manage.py"
TARGET_HOST = "localhost"
TARGET_PORT = "5433"
TARGET_DATABASE = "h2optima"
TARGET_ADMIN = "postgres"


def read_env(content: str) -> dict[str, str]:
    values = {}
    for raw_line in content.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip().strip('"').strip("'")
    return values


def replace_env_value(content: str, key: str, value: str) -> str:
    pattern = rf"(?m)^{re.escape(key)}=.*$"
    replacement = f"{key}={value}"
    if re.search(pattern, content):
        return re.sub(pattern, replacement, content)
    suffix = "" if content.endswith("\n") else "\n"
    return f"{content}{suffix}{replacement}\n"


def run_manage(*arguments: str) -> None:
    subprocess.run(
        [sys.executable, str(MANAGE_PATH), *arguments],
        cwd=PROJECT_ROOT,
        check=True,
    )


def main() -> None:
    if not ENV_PATH.exists():
        raise SystemExit("No existe .env. Ejecuta primero la configuración del proyecto.")

    original_env = ENV_PATH.read_text(encoding="utf-8-sig")
    env_values = read_env(original_env)
    application_user = env_values.get("POSTGRES_USER", "h2optima")
    application_password = env_values.get("POSTGRES_PASSWORD")
    if not application_password:
        raise SystemExit("POSTGRES_PASSWORD no está configurado en .env.")

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_path = Path(tempfile.gettempdir()) / f"h2optima_migration_{timestamp}.json"
    admin_password = os.environ.pop("H2OPTIMA_PG18_ADMIN_PASSWORD", "")
    if not admin_password:
        admin_password = getpass.getpass(
            "Contraseña del usuario postgres de PostgreSQL 18: "
        )
    if not admin_password:
        raise SystemExit("La contraseña administrativa no puede estar vacía.")

    print("[1/6] Verificando PostgreSQL 18...")
    with psycopg.connect(
        host=TARGET_HOST,
        port=TARGET_PORT,
        dbname="postgres",
        user=TARGET_ADMIN,
        password=admin_password,
        autocommit=True,
    ) as admin_connection:
        with admin_connection.cursor() as cursor:
            cursor.execute("SHOW server_version")
            server_version = cursor.fetchone()[0]
            if not server_version.startswith("18"):
                raise SystemExit(
                    f"El puerto {TARGET_PORT} respondió con PostgreSQL {server_version}, no 18."
                )

            cursor.execute(
                "SELECT 1 FROM pg_database WHERE datname = %s", (TARGET_DATABASE,)
            )
            database_exists = cursor.fetchone() is not None

    if database_exists:
        with psycopg.connect(
            host=TARGET_HOST,
            port=TARGET_PORT,
            dbname=TARGET_DATABASE,
            user=TARGET_ADMIN,
            password=admin_password,
        ) as existing_connection:
            with existing_connection.cursor() as cursor:
                cursor.execute("SELECT to_regclass('public.auth_user')")
                if cursor.fetchone()[0] is not None:
                    raise SystemExit(
                        "La base h2optima de PostgreSQL 18 ya contiene tablas. "
                        "No se sobrescribió ningún dato."
                    )

    print("[2/6] Creando copia temporal de los datos actuales...")
    run_manage(
        "dumpdata",
        "--exclude",
        "contenttypes",
        "--exclude",
        "auth.permission",
        "--exclude",
        "admin.logentry",
        "--exclude",
        "sessions.session",
        "--natural-foreign",
        "--output",
        str(backup_path),
    )

    print("[3/6] Creando usuario y base h2optima en PostgreSQL 18...")
    with psycopg.connect(
        host=TARGET_HOST,
        port=TARGET_PORT,
        dbname="postgres",
        user=TARGET_ADMIN,
        password=admin_password,
        autocommit=True,
    ) as admin_connection:
        with admin_connection.cursor() as cursor:
            cursor.execute(
                "SELECT 1 FROM pg_roles WHERE rolname = %s", (application_user,)
            )
            role_exists = cursor.fetchone() is not None
            role_statement = (
                sql.SQL("ALTER ROLE {} WITH LOGIN PASSWORD {}")
                if role_exists
                else sql.SQL("CREATE ROLE {} WITH LOGIN PASSWORD {}")
            )
            cursor.execute(
                role_statement.format(
                    sql.Identifier(application_user),
                    sql.Literal(application_password),
                )
            )
            if not database_exists:
                cursor.execute(
                    sql.SQL("CREATE DATABASE {} OWNER {}").format(
                        sql.Identifier(TARGET_DATABASE),
                        sql.Identifier(application_user),
                    )
                )

    with psycopg.connect(
        host=TARGET_HOST,
        port=TARGET_PORT,
        dbname=TARGET_DATABASE,
        user=TARGET_ADMIN,
        password=admin_password,
        autocommit=True,
    ) as database_connection:
        with database_connection.cursor() as cursor:
            cursor.execute(
                sql.SQL("ALTER DATABASE {} OWNER TO {}").format(
                    sql.Identifier(TARGET_DATABASE),
                    sql.Identifier(application_user),
                )
            )
            cursor.execute(
                sql.SQL("ALTER SCHEMA public OWNER TO {}").format(
                    sql.Identifier(application_user)
                )
            )
            cursor.execute(
                sql.SQL("GRANT ALL ON SCHEMA public TO {}").format(
                    sql.Identifier(application_user)
                )
            )

    updated_env = original_env
    updated_env = replace_env_value(updated_env, "POSTGRES_HOST", TARGET_HOST)
    updated_env = replace_env_value(updated_env, "POSTGRES_PORT", TARGET_PORT)
    updated_env = replace_env_value(updated_env, "POSTGRES_DB", TARGET_DATABASE)
    updated_env = replace_env_value(updated_env, "POSTGRES_USER", application_user)

    try:
        print("[4/6] Apuntando Django a localhost:5433...")
        ENV_PATH.write_text(updated_env, encoding="utf-8")
        print("[5/6] Creando las tablas y restaurando la información...")
        run_manage("migrate", "--noinput")
        if backup_path.exists() and backup_path.stat().st_size > 2:
            run_manage("loaddata", str(backup_path))
        print("[6/6] Verificando la nueva conexión...")
        run_manage("check")
    except Exception:
        ENV_PATH.write_text(original_env, encoding="utf-8")
        print(
            "La migración no terminó. Se restauró la configuración anterior de .env.",
            file=sys.stderr,
        )
        raise
    finally:
        admin_password = ""

    if backup_path.exists():
        backup_path.unlink()
    print(
        f"Migración completa: {TARGET_DATABASE} está en PostgreSQL 18 "
        f"({TARGET_HOST}:{TARGET_PORT})."
    )


if __name__ == "__main__":
    main()
