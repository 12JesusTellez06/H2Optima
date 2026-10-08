# Base de datos PostgreSQL 18

H2Optima utiliza la instalación local de PostgreSQL 18.6 x64. Django, la
interfaz y la IA se ejecutan fuera del servidor y se conectan con los valores de
`.env`.

## Conexión activa

- servidor: `localhost`;
- IP: `127.0.0.1`;
- puerto: `5433`;
- base: `h2optima`;
- usuario de la aplicación: `h2optima`;
- servicio de Windows: `postgresql-x64-18`;
- administrador gráfico: pgAdmin 4.

El usuario `postgres` se reserva para administración. La aplicación usa el rol
separado `h2optima`, con acceso únicamente a su propia base.

## Carpetas

- `schema/`: modelo entidad-relación y documentación técnica;
- `seeds/`: catálogos versionados;
- `docker/`: inicialización de la alternativa opcional con Docker.

Las cuentas institucionales viven en `auth_user`. Consulta
`schema/USUARIOS.md` para conocer sus columnas y la consulta SQL segura.

## Consulta en pgAdmin

Despliega `Servers > PostgreSQL 18 > Databases > h2optima > Schemas > public >
Tables`. Si la base no aparece inmediatamente, usa **Refresh** sobre
`Databases`.

## Alternativa Docker

`docker-compose.yml` se conserva para pruebas aisladas. Usa el puerto anfitrión
`5432` mediante `POSTGRES_DOCKER_PORT`, por lo que no interfiere con PostgreSQL
18 en el puerto `5433`. No deben ejecutarse ambas bases como si fueran la misma:
la conexión activa siempre es la indicada en `.env`.
