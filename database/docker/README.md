# Inicialización de PostgreSQL en Docker

`init/01_bases_por_servicio.sql` se ejecuta automáticamente **solo la primera vez**
que se crea el volumen `h2optima_ms_pgdata` y crea una base por microservicio.

Las tablas no se definen aquí: cada microservicio aplica sus migraciones de
Django al iniciar (`entrypoint.py`).
