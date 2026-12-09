# Tabla de usuarios y credenciales

El microservicio ms-usuarios almacena todas las cuentas en la tabla `auth_user`
de su base `h2o_usuarios` (PostgreSQL en Docker, puerto 5434 para pgAdmin). No se
duplica la contraseña en otra tabla porque eso produciría inconsistencias y un
riesgo de seguridad.

Columnas principales:

| Columna | Contenido |
|---|---|
| `id` | Identificador interno. |
| `username` | Correo usado para iniciar sesión. |
| `email` | Correo institucional. |
| `password` | Hash irreversible; nunca contiene la contraseña original. |
| `first_name`, `last_name` | Nombre de la persona. |
| `is_staff` | `true` para Jefe y `false` para Trabajador. |
| `is_active` | Indica si la cuenta puede ingresar. |
| `last_login` | Último inicio de sesión. |
| `date_joined` | Fecha de creación. |

Consulta de solo lectura para PostgreSQL:

```sql
SELECT
    id,
    email AS correo,
    first_name AS nombres,
    last_name AS apellidos,
    CASE WHEN is_staff THEN 'JEFE' ELSE 'TRABAJADOR' END AS rol,
    CASE WHEN is_active THEN 'ACTIVO' ELSE 'BLOQUEADO' END AS estado,
    password AS hash_contrasena,
    last_login,
    date_joined
FROM auth_user
ORDER BY id;
```

El hash no se puede convertir nuevamente a la contraseña. Cuando alguien la
olvida, la operación correcta es generar una contraseña nueva desde el panel de
jefatura.
