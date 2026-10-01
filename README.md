# H2Optima Jiquilpan

H2Optima es un proyecto escolar para apoyar la predicción de demanda y la planeación del tandeo de agua potable en la cabecera municipal de Jiquilpan de Juárez, Michoacán.

El repositorio contiene la arquitectura base. Todavía no controla válvulas ni toma decisiones operativas reales. Las recomendaciones futuras deberán ser revisadas y autorizadas por personal del organismo operador.

## Alcance inicial

- Caso de estudio: cabecera municipal de Jiquilpan de Juárez.
- Unidad de análisis: sector o colonia.
- Horizonte de predicción: 24 a 72 horas.
- Salidas: nivel de riesgo, demanda estimada y propuesta de horario de tandeo.
- Datos iniciales: simulados hasta contar con autorización y datos del OOAPAS.

## Arquitectura

```text
Usuarios operadores
       |
       v
Frontend Django ---- API REST ---- Servicios de dominio
                                      |
                        +-------------+-------------+
                        |                           |
                    PostgreSQL                  Motor IA
                     PostGIS             predicción y optimización
                        |                           |
                        +---------- Redis ----------+
```

## Estructura del repositorio

```text
H2Optima/
|-- backend/          Configuración Django, API y módulos de negocio
|-- frontend/         Plantillas, estilos, scripts y componentes visuales
|-- database/         Esquema SQL, migraciones, semillas y respaldos
|-- ml/               Predicción de demanda y optimización de tandeo
|-- data/             Datos crudos, procesados y sintéticos
|-- docs/             Visión, arquitectura, requisitos y gestión del proyecto
|-- infrastructure/   Docker, PostGIS, Redis y despliegue
|-- scripts/          Automatización local
`-- tests/            Pruebas unitarias, integración y extremo a extremo
```

La base de datos y la estructura de la página están separadas intencionalmente en `database/` y `frontend/`.

## Tecnologías propuestas

- Python 3.12 o superior.
- Django 5.2 LTS y Django REST Framework.
- PostgreSQL con PostGIS.
- Redis y Celery para procesos programados.
- XGBoost como primer modelo candidato.
- PuLP u OR-Tools para optimización.
- Leaflet para el mapa interactivo.
- Docker Compose para desarrollo local.

## Inicio rápido cuando se autorice programar

1. Copiar `.env.example` como `.env`.
2. Crear un entorno virtual de Python.
3. Instalar `requirements/dev.txt`.
4. Levantar PostgreSQL y Redis con `docker compose up -d db redis`.
5. Ejecutar migraciones de Django.
6. Cargar las semillas o los datos sintéticos autorizados.

## Documentación principal

- `docs/deliverables/H2Optima_Vision_y_Arquitectura.docx`
- `docs/architecture/ARCHITECTURE.md`
- `docs/requirements/REQUISITOS.md`
- `docs/project_management/BACKLOG.md`
- `docs/project_management/jira_import.csv`
- `database/schema/ERD.md`
- `frontend/README.md`

## Estado

Fase actual: planeación y preparación del repositorio.

Sprint 1 propuesto: cimientos técnicos, autenticación, catálogo territorial y carga inicial de datos.
