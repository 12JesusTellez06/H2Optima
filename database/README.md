# Base de datos en Docker

PostgreSQL 16 con PostGIS es la unica base de datos de H2Optima. La interfaz y el modelo de IA se ejecutan fuera del contenedor; se comunican con PostgreSQL por `127.0.0.1:5432`.

Django usa el backend PostgreSQL estandar porque los modelos actuales no contienen columnas geometricas. La extension PostGIS queda habilitada en el servidor para incorporar poligonos y coordenadas posteriormente sin instalar GDAL en Windows.

- `docker/init/`: extensiones SQL aplicadas al crear por primera vez el volumen.
- `schema/`: modelo entidad-relacion y documentacion tecnica.
- `seeds/`: catalogos versionados; la carga ejecutable esta en el comando Django `seed_jiquilpan`.

Los datos reales del motor viven en el volumen Docker `h2optima_postgres_data`, no dentro de `frontend/`, `backend/` ni en un archivo SQLite.

## Comandos

```powershell
docker compose up -d db
docker compose ps
docker compose logs -f db
docker compose stop db
```

Para borrar la base completa se tendria que eliminar deliberadamente el volumen. `docker compose stop` y `docker compose down` no borran los datos.

