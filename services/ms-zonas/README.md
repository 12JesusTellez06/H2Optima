# ms-zonas

Microservicio de **datos territoriales y operativos** de Jiquilpan.

- Tecnología: Django + Django REST Framework · Base: `h2o_zonas`
- Ruta en el gateway: `/api/zonas/`

| Archivo | Qué hace |
| --- | --- |
| `zonas/models.py` | Colonias, lecturas diarias de telemetría e incidencias. |
| `zonas/automation.py` | Reúne las 11 variables del modelo y consulta el clima en Open-Meteo (con respaldo climatológico). |
| `zonas/views.py` | Catálogo, variables por zona y fecha, calendario e historial. |
| `zonas/management/commands/seed_jiquilpan.py` | Carga las 10 colonias y 31 días de datos de demostración. |

Al iniciar el contenedor se ejecuta `seed_jiquilpan --si-vacio`: solo carga
datos si la base está vacía.

Pruebas: `python manage.py test --settings=config.settings_test`
