# web (portal)

Servicio de **presentación**. Muestra las páginas y obtiene todos los datos de
los microservicios por HTTP. No tiene base de datos.

- Tecnología: Django (plantillas) · Ruta en el gateway: `/`
- La sesión es una cookie firmada que contiene el token JWT.
- El JavaScript llama a `/portal-api/...` y el portal reenvía a ms-pronosticos,
  así el token nunca queda expuesto en el navegador.

| Archivo | Qué hace |
| --- | --- |
| `portal/api.py` | Cliente HTTP hacia ms-usuarios, ms-zonas y ms-pronosticos. |
| `portal/auth.py` | Sesión, roles y renovación del token. |
| `portal/views.py` | Páginas de acceso, pronóstico, metodología y jefatura. |
| `portal/middleware.py` | Página clara cuando un microservicio no responde. |
| `frontend/` | Plantillas HTML, CSS, JavaScript e imágenes. |

Pruebas: `python manage.py test --settings=config.settings_test`
