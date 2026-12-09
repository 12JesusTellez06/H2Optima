# Bases de datos

H2Optima sigue el patrón **una base de datos por microservicio**. Un solo
contenedor `postgres` (PostgreSQL 16) aloja cuatro bases independientes:

| Base | Dueño | Tablas principales |
| --- | --- | --- |
| `h2o_usuarios` | ms-usuarios | `auth_user`, `usuarios_operatorprofile`, `usuarios_whatsappcontact`, `usuarios_activitylog` |
| `h2o_zonas` | ms-zonas | `zonas_zone`, `zonas_telemetryreading`, `zonas_dailyincidentaggregate` |
| `h2o_pronosticos` | ms-pronosticos | `pronosticos_demandforecast` |
| `h2o_notificaciones` | ms-notificaciones | `notificaciones_message` |

`ms-ia` y `web` no tienen base de datos.

Ningún servicio se conecta a la base de otro. Cuando ms-pronosticos necesita el
nombre de una zona lo pide a ms-zonas por HTTP, y guarda una copia junto al
pronóstico para que el historial sea trazable.

## Carpetas

- `docker/init/01_bases_por_servicio.sql`: crea las cuatro bases la primera vez que se crea el volumen.
- `schema/`: modelo entidad-relación y documentación de la tabla de usuarios.
- `seeds/zonas_jiquilpan.csv`: catálogo de colonias (ms-zonas lo carga solo con `seed_jiquilpan`).

Las tablas las crea cada microservicio con sus propias migraciones al arrancar.
Los datos persisten en el volumen de Docker `h2optima_ms_pgdata`.

## Consultar con pgAdmin

1. Clic derecho en **Servers → Register → Server**.
2. Nombre: `H2Optima Docker`.
3. Conexión: host `localhost`, puerto `5434`, usuario y contraseña de `POSTGRES_USER` /
   `POSTGRES_PASSWORD` en `.env`.
4. Despliega `Databases`: aparecen `h2o_usuarios`, `h2o_zonas`, `h2o_pronosticos` y `h2o_notificaciones`.

## Reiniciar desde cero

```powershell
docker compose down -v   # ¡borra el volumen y todos los datos!
docker compose up -d --build
```
