# PostgreSQL/PostGIS

Esta carpeta pertenece exclusivamente a la infraestructura de la base de datos.

- `init/001_extensions.sql` habilita PostGIS y pgcrypto al crear un volumen nuevo.
- El contenido persistente no se guarda aqui: Docker lo mantiene en el volumen `h2optima_postgres_data`.
- Las migraciones de tablas siguen en cada aplicacion Django para conservar su historial versionado.

La interfaz web no debe almacenar datos operativos en archivos HTML, JavaScript o JSON locales.
