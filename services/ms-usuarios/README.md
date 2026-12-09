# ms-usuarios

Microservicio de **identidad**: cuentas, roles (jefe / trabajador), credenciales
institucionales, emisión de tokens JWT y bitácora central de actividad.

- Tecnología: Django + Django REST Framework · Base: `h2o_usuarios`
- Ruta en el gateway: `/api/usuarios/`
- Es el único servicio que **emite** tokens; los demás solo los validan.

| Archivo | Qué hace |
| --- | --- |
| `usuarios/models.py` | Perfil del trabajador (región por clave) y bitácora. |
| `usuarios/credentials.py` | Genera el correo `@jiquilpan.gob.mx` y la contraseña inicial. |
| `usuarios/security.py` | Emite y valida el JWT; comprueba que la cuenta siga activa. |
| `usuarios/views.py` | Endpoints de acceso, jefatura y bitácora. |
| `usuarios/clients.py` | Consulta a ms-zonas para validar la región asignada. |
| `entrypoint.py` | Espera la base, migra e inicia gunicorn. |

Comandos útiles dentro del contenedor:

```powershell
docker compose exec ms-usuarios python manage.py create_h2optima_boss --email jefe@jiquilpan.gob.mx
docker compose exec ms-usuarios python manage.py list_h2optima_users
```

Pruebas: `python manage.py test --settings=config.settings_test`
