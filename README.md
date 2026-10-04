<p align="center">
  <img src="frontend/static/img/h2optima-logo.png" alt="Logotipo de H2Optima" width="180">
</p>

<h1 align="center">H2Optima Jiquilpan</h1>

<p align="center">
  Sistema de predicción de demanda y apoyo a la planeación de agua potable<br>
  para Jiquilpan de Juárez, Michoacán.
</p>

<p align="center">
  <img alt="Python" src="https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white">
  <img alt="Django" src="https://img.shields.io/badge/Django-5.2-092E20?logo=django&logoColor=white">
  <img alt="PostgreSQL" src="https://img.shields.io/badge/PostgreSQL-PostGIS-4169E1?logo=postgresql&logoColor=white">
  <img alt="Docker" src="https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white">
  <img alt="Estado" src="https://img.shields.io/badge/estado-prototipo%20funcional-00A88F">
</p>

![Panorámica de Jiquilpan](frontend/static/img/jiquilpan-panoramica.jpg)

## Descripción

H2Optima es un prototipo académico que integra Django, PostgreSQL/PostGIS y un
modelo XGBoost para estimar la demanda diaria de agua por zona. Su propósito es
dar a un operador información histórica, un pronóstico auditable y una base
técnica para preparar planes de distribución más informados.

El alcance actual se concentra en diez zonas de Jiquilpan. Los datos de
demostración son sintéticos y están identificados como tales en el sistema. El
proyecto **no controla válvulas ni sustituye decisiones del organismo operador**.

## Funcionalidades implementadas

- Panel web con navegación independiente para pronóstico y metodología.
- Pronóstico automático usando zona y fecha como entradas del operador.
- Modo manual para capturar las variables cuando el operador lo requiera.
- Consulta del historial completo de días registrados.
- Persistencia de zonas, telemetría, incidencias y pronósticos en PostgreSQL.
- Catálogo inicial de diez zonas de Jiquilpan y 31 días reproducibles de prueba.
- API REST para consultar el modelo y solicitar predicciones.
- Modelo XGBoost integrado con métricas y metadatos versionados.
- Pruebas automatizadas para servicios, validaciones, API y navegación.

## Arquitectura

```text
Operador
   |
   v
Interfaz Django ---- API REST ---- Servicios de predicción
                                         |
                          +--------------+--------------+
                          |                             |
                 PostgreSQL + PostGIS             Modelo XGBoost
                       en Docker                  ejecutado en Python
```

La separación es intencional: Docker administra únicamente la base de datos;
Django, la interfaz y la IA se ejecutan localmente desde Visual Studio Code.

## Estructura del repositorio

| Ruta | Contenido |
| --- | --- |
| `backend/` | Configuración Django, modelos, migraciones, API y pruebas. |
| `frontend/` | Plantillas HTML, estilos, JavaScript, logotipo e imágenes. |
| `database/` | Inicialización de PostGIS, esquema conceptual y semillas. |
| `ml/` | Reconstrucción, carga y artefactos del modelo de IA. |
| `data/` | Dataset sintético empleado para demostración y entrenamiento. |
| `requirements/` | Dependencias separadas para base, desarrollo y producción. |
| `scripts/` | Automatización de instalación y preparación local. |
| `.github/` | Verificación automática y plantilla para cambios en GitHub. |

Los documentos escolares se entregan fuera del código en
`H2Optima_Documentacion_Completa.docx`.

## Requisitos

- Windows 10 u 11.
- Python 3.12.
- Docker Desktop con Docker Compose.
- Git y Visual Studio Code.

## Instalación desde cero

Abre PowerShell en la raíz del repositorio y ejecuta:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements\dev.txt
Copy-Item .env.example .env
.\scripts\setup.ps1
```

El script inicia PostgreSQL/PostGIS en Docker, espera a que esté disponible,
aplica las migraciones y carga el catálogo de demostración.

## Ejecución diaria

Con Docker Desktop abierto:

```powershell
docker compose up -d db
.\.venv\Scripts\python.exe backend\manage.py runserver
```

Después abre:

- Aplicación: <http://127.0.0.1:8000/pronostico/>
- Metodología e historial: <http://127.0.0.1:8000/metodologia/>
- Administración Django: <http://127.0.0.1:8000/admin/>
- Salud de la API: <http://127.0.0.1:8000/api/v1/health/>

Para detener únicamente la base de datos:

```powershell
docker compose stop db
```

Los datos permanecen en el volumen `h2optima_postgres_data`.

## API principal

| Método | Ruta | Propósito |
| --- | --- | --- |
| `GET` | `/api/v1/health/` | Confirma que Django responde. |
| `GET` | `/api/v1/predicciones/modelo/` | Devuelve el estado y metadatos del modelo. |
| `POST` | `/api/v1/predicciones/demanda/` | Genera y registra un pronóstico. |

Ejemplo mínimo de solicitud automática:

```json
{
  "zona": "JIQ-CEN",
  "fecha": "2026-10-05"
}
```

## Inteligencia artificial

El modelo utiliza variables climáticas, operativas, incidencias, calendario y
rezagos históricos de consumo. El backend reúne automáticamente esas variables,
carga el pipeline XGBoost y guarda la procedencia de los datos usados.

Métricas sobre el conjunto sintético de prueba:

| Métrica | Resultado |
| --- | ---: |
| R² | 0.9519 |
| MAPE | 2.854 % |
| MAE | 31.892 m³ |
| RMSE | 40.545 m³ |

Estas métricas demuestran el funcionamiento técnico con datos sintéticos; no
equivalen a una validación operativa con datos oficiales de consumo.

Para reconstruir los artefactos después de cambiar de plataforma:

```powershell
.\.venv\Scripts\python.exe ml\rebuild_model.py
```

## Calidad y pruebas

```powershell
.\.venv\Scripts\python.exe backend\manage.py check
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m ruff check backend ml
```

GitHub Actions ejecuta estas comprobaciones en cada cambio enviado a `main` y
en cada pull request. Las pruebas unitarias locales usan una base SQLite efímera
que se elimina al terminar; la aplicación y la integración automática continúan
validándose con PostgreSQL/PostGIS.

## Variables y seguridad

`.env.example` documenta la configuración necesaria. El archivo `.env` real no
se versiona porque puede contener secretos. Antes de un despliegue se deben
cambiar `DJANGO_SECRET_KEY` y `POSTGRES_PASSWORD`, desactivar el modo de
depuración y configurar los dominios permitidos.

## Flujo de colaboración

1. Actualizar `main` y crear una rama: `git switch -c feature/nombre-corto`.
2. Realizar un cambio pequeño y verificable.
3. Ejecutar las pruebas y el analizador de código.
4. Crear un commit claro, por ejemplo: `feat: agrega historial por zona`.
5. Subir la rama y abrir un pull request para revisión.

Las reglas completas están en [CONTRIBUTING.md](CONTRIBUTING.md).

## Estado y siguientes pasos

La versión actual es un **prototipo funcional para demostración escolar**. Los
siguientes incrementos recomendados son autenticación y permisos, incorporación
de datos oficiales validados, monitoreo continuo del modelo y optimización del
plan de tandeo con restricciones hidráulicas reales.

## Equipo

- José de Jesús Téllez Olloqui — backend, integración, IA y documentación.
- Diego Lomelí — frontend, validación funcional y apoyo en gestión del proyecto.

## Uso responsable

Repositorio privado de uso académico. Cualquier uso operativo requiere revisión
de seguridad, validación de datos, evaluación hidráulica y autorización formal
del organismo responsable del agua potable.
