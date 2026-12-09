# ms-pronosticos

Microservicio **orquestador**: coordina a los demás servicios para generar un
pronóstico y lo guarda con folio.

- Tecnología: Django + Django REST Framework · Base: `h2o_pronosticos`
- Ruta en el gateway: `/api/pronosticos/`

Flujo de `POST demanda/`:

1. Valida la entrada y que la zona sea la región del trabajador.
2. Automático: pide las variables a **ms-zonas**. Manual: usa las del operador.
3. Pide la predicción a **ms-ia**.
4. Guarda el pronóstico y lo registra en la bitácora de **ms-usuarios**.

Si un servicio no responde devuelve `503` con el nombre del servicio caído.

| Archivo | Qué hace |
| --- | --- |
| `pronosticos/models.py` | Pronóstico con copia del usuario y de la zona. |
| `pronosticos/clients.py` | Llamadas HTTP a ms-zonas, ms-ia y ms-usuarios. |
| `pronosticos/views.py` | Orquestación y consultas para jefatura. |

Pruebas: `python manage.py test --settings=config.settings_test`
