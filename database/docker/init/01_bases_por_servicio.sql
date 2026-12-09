-- Se ejecuta automáticamente la primera vez que se crea el contenedor de PostgreSQL.
-- Patrón "una base de datos por microservicio": ningún servicio lee la base de otro.

CREATE DATABASE h2o_usuarios;     -- ms-usuarios: cuentas, perfiles y bitácora
CREATE DATABASE h2o_zonas;        -- ms-zonas: colonias, telemetría e incidencias
CREATE DATABASE h2o_pronosticos;  -- ms-pronosticos: pronósticos con folio
CREATE DATABASE h2o_notificaciones; -- ms-notificaciones: mensajes de WhatsApp

COMMENT ON DATABASE h2o_usuarios    IS 'H2Optima · ms-usuarios';
COMMENT ON DATABASE h2o_zonas       IS 'H2Optima · ms-zonas';
COMMENT ON DATABASE h2o_pronosticos IS 'H2Optima · ms-pronosticos';
COMMENT ON DATABASE h2o_notificaciones IS 'H2Optima · ms-notificaciones';
