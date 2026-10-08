# Módulos activos de Django

- `geography`: catálogo de las diez zonas reales de Jiquilpan.
- `telemetry`: consumo, nivel de tanque y horas de suministro por zona y día.
- `incidents`: cantidades diarias de fugas y reportes sin agua.
- `forecasting`: historial auditable de los pronósticos generados.
- `predictions`: automatización de variables, validación, carga de XGBoost y API.
- `dashboard`: páginas de Pronóstico y Metodología.
- `accounts`: roles, generación de credenciales, control de personal y bitácora.

Cada módulo conserva solamente la responsabilidad indicada. La información se
almacena en PostgreSQL/PostGIS dentro de Docker; estos archivos contienen la
lógica y la estructura de las tablas, no la base de datos física.

