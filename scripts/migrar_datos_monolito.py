"""Copia los datos de la versión monolítica a las bases de los microservicios.

Se ejecuta UNA sola vez, desde Windows, con los contenedores ya iniciados:

    .venv-windows\\Scripts\\python.exe scripts\\migrar_datos_monolito.py

Origen  : PostgreSQL 18 local (datos de .env.monolito, puerto 5433).
Destino : PostgreSQL de Docker (datos de .env, puerto POSTGRES_PUERTO_PGADMIN).

Qué copia:
  * Usuarios (con su contraseña cifrada: siguen entrando con la misma),
    grupos, perfiles de trabajador y bitácora   -> h2o_usuarios
  * Pronósticos con su folio                     -> h2o_pronosticos
Las zonas y la telemetría no se copian: ms-zonas las genera solo.
Se puede ejecutar varias veces: lo que ya existe no se duplica.
"""

import sys
from getpass import getpass
from pathlib import Path

import psycopg
from psycopg.types.json import Jsonb

ROOT = Path(__file__).resolve().parent.parent


def read_env(path):
    values = {}
    if not path.exists():
        return values
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            values[key.strip()] = value.strip()
    return values


def connect_source():
    old = read_env(ROOT / ".env.monolito")
    password = old.get("POSTGRES_PASSWORD") or getpass(
        "Contraseña de la base anterior (h2optima): "
    )
    return psycopg.connect(
        host=old.get("POSTGRES_HOST", "localhost"),
        port=old.get("POSTGRES_PORT", "5433"),
        dbname=old.get("POSTGRES_DB", "h2optima"),
        user=old.get("POSTGRES_USER", "h2optima"),
        password=password,
    )


def connect_target(dbname):
    new = read_env(ROOT / ".env")
    if "POSTGRES_PASSWORD" not in new:
        sys.exit("No existe .env con POSTGRES_PASSWORD. Ejecuta primero INICIAR_H2OPTIMA.cmd")
    return psycopg.connect(
        host="localhost",
        port=new.get("POSTGRES_PUERTO_PGADMIN", "5434"),
        dbname=dbname,
        user=new.get("POSTGRES_USER", "h2optima"),
        password=new["POSTGRES_PASSWORD"],
    )


def reset_sequence(cursor, table):
    cursor.execute(
        f"SELECT setval(pg_get_serial_sequence('{table}', 'id'), "
        f"COALESCE((SELECT MAX(id) FROM {table}), 1))"
    )


def copy_users(source, target):
    src, dst = source.cursor(), target.cursor()
    src.execute(
        "SELECT id, password, last_login, is_superuser, username, first_name, last_name, "
        "email, is_staff, is_active, date_joined FROM auth_user ORDER BY id"
    )
    users = src.fetchall()
    for row in users:
        dst.execute(
            "INSERT INTO auth_user (id, password, last_login, is_superuser, username, first_name, "
            "last_name, email, is_staff, is_active, date_joined) "
            "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING",
            row,
        )
    reset_sequence(dst, "auth_user")

    src.execute(
        "SELECT g.name, ug.user_id FROM auth_user_groups ug JOIN auth_group g ON g.id = ug.group_id"
    )
    for group_name, user_id in src.fetchall():
        dst.execute(
            "INSERT INTO auth_group (name) VALUES (%s) ON CONFLICT (name) DO NOTHING", (group_name,)
        )
        dst.execute(
            "INSERT INTO auth_user_groups (user_id, group_id) "
            "SELECT %s, id FROM auth_group WHERE name = %s ON CONFLICT DO NOTHING",
            (user_id, group_name),
        )

    src.execute(
        "SELECT p.id, p.user_id, p.paternal_surname, p.maternal_surname, "
        "COALESCE(z.code, ''), COALESCE(z.name, ''), p.created_by_id, p.created_at "
        "FROM accounts_operatorprofile p LEFT JOIN geography_zone z ON z.id = p.zone_id"
    )
    profiles = src.fetchall()
    for row in profiles:
        dst.execute(
            "INSERT INTO usuarios_operatorprofile (id, user_id, paternal_surname, "
            "maternal_surname, "
            "zone_code, zone_name, created_by_id, created_at) "
            "VALUES (%s,%s,%s,%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING",
            row,
        )
    reset_sequence(dst, "usuarios_operatorprofile")

    src.execute(
        "SELECT id, user_id, action, module, description, successful, metadata, ip_address, "
        "created_at FROM accounts_activitylog ORDER BY id"
    )
    activities = src.fetchall()
    for row in activities:
        values = list(row)
        values[6] = Jsonb(values[6] or {})
        dst.execute(
            "INSERT INTO usuarios_activitylog (id, user_id, action, module, description, "
            "successful, metadata, ip_address, created_at, source_service) "
            "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,'monolito') ON CONFLICT DO NOTHING",
            values,
        )
    reset_sequence(dst, "usuarios_activitylog")
    return len(users), len(profiles), len(activities)


def copy_forecasts(source, target):
    src, dst = source.cursor(), target.cursor()
    src.execute(
        "SELECT f.id, f.created_by_id, COALESCE(u.email, ''), "
        "COALESCE(TRIM(u.first_name || ' ' || u.last_name), ''), "
        "CASE WHEN u.is_staff THEN 'jefe' WHEN u.id IS NULL THEN '' ELSE 'trabajador' END, "
        "z.code, z.name, f.target_date, f.predicted_demand_m3, f.lower_bound_m3, "
        "f.upper_bound_m3, f.demand_pressure, f.model_name, f.model_version, "
        "f.feature_snapshot, f.provenance, f.created_at "
        "FROM forecasting_demandforecast f "
        "JOIN geography_zone z ON z.id = f.zone_id "
        "LEFT JOIN auth_user u ON u.id = f.created_by_id ORDER BY f.id"
    )
    rows = src.fetchall()
    for row in rows:
        values = list(row)
        provenance = values[15] or {}
        mode = "manual" if provenance.get("operador") == "captura_manual" else "automatico"
        values[14] = Jsonb(values[14] or {})
        values[15] = Jsonb(provenance)
        dst.execute(
            "INSERT INTO pronosticos_demandforecast (id, created_by_id, created_by_email, "
            "created_by_name, created_by_role, zone_code, zone_name, target_date, "
            "predicted_demand_m3, lower_bound_m3, upper_bound_m3, demand_pressure, model_name, "
            "model_version, feature_snapshot, provenance, created_at, capture_mode) "
            "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) "
            "ON CONFLICT DO NOTHING",
            [*values, mode],
        )
    reset_sequence(dst, "pronosticos_demandforecast")
    return len(rows)


def main():
    print("Conectando con la base anterior (PostgreSQL 18, puerto 5433)...")
    with connect_source() as source:
        with connect_target("h2o_usuarios") as target:
            users, profiles, activities = copy_users(source, target)
        print(
            f"  ms-usuarios     : {users} usuarios, {profiles} perfiles, {activities} actividades"
        )
        with connect_target("h2o_pronosticos") as target:
            forecasts = copy_forecasts(source, target)
        print(f"  ms-pronosticos  : {forecasts} pronósticos")
    print("Migración terminada. Las cuentas conservan su contraseña.")


if __name__ == "__main__":
    main()
