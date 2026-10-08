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
  <img alt="PostgreSQL" src="https://img.shields.io/badge/PostgreSQL-18.6-4169E1?logo=postgresql&logoColor=white">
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

- Acceso institucional separado para trabajadores y jefatura.
- Generación automática de correo `@jiquilpan.gob.mx` y contraseña inicial.
- Panel de jefatura para cuentas, credenciales y bitácora de actividad.
- Navegación de jefatura separada para resumen, personal, actividad y altas.
- Edición, bloqueo y restablecimiento seguro de credenciales por trabajador.
- Región operativa asignada a cada trabajador con acceso limitado a esa zona.
- Consulta independiente de pronósticos diarios y del historial de cada trabajador.
- Panel, metodología y API de predicción protegidos mediante roles.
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
                  PostgreSQL 18.6                 Modelo XGBoost
                  localhost:5433                 ejecutado en Python
```

La base de datos se ejecuta como servicio local de PostgreSQL 18.6. Django, la
interfaz y la IA se ejecutan desde Visual Studio Code. `docker-compose.yml` se
conserva solamente como alternativa de desarrollo y utiliza el puerto 5432.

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

## Gestión del proyecto en Jira

La planeación y el seguimiento se realizan en el tablero de
[H2Optima Jiquilpan en Jira](https://h2optima-jiquilpan.atlassian.net/jira/software/projects/TAREA/boards/1).
Las actividades utilizan la clave `TAREA-#`, se agrupan en cinco sprints y se
dividen en subtareas con responsable, prioridad, dificultad y fecha de entrega.
El tablero conserva el historial de las actividades terminadas y permite revisar
el avance de José de Jesús y Diego.

## Requisitos

- Windows 10 u 11.
- Python 3.12.
- PostgreSQL 18.6 x64, servicio `postgresql-x64-18`, puerto 5433.
- Docker Desktop es opcional y únicamente sirve como alternativa.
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

El script comprueba la conexión configurada en `.env`, aplica las migraciones y
carga el catálogo de demostración.

## Ejecución diaria

La forma recomendada en Windows comprueba PostgreSQL, aplica migraciones,
inicia Django sin el recargador problemático y abre el acceso institucional:

```powershell
.\scripts\start_local.ps1
```

También puedes hacer doble clic en `INICIAR_H2OPTIMA.cmd` desde el Explorador de
archivos. El iniciador aplica migraciones, espera hasta que Django responda y solo
entonces abre el navegador. No cierres su ventana mientras utilices el sistema.
En Windows, el iniciador utiliza `.venv-windows` cuando existe y conserva `.venv`
como alternativa para otros equipos.
La dirección estable del proyecto en este equipo es <http://[::1]:8080/>. Si prefieres
iniciarlo manualmente, usa:

```powershell
.\.venv-windows\Scripts\python.exe -u backend\manage.py runserver "[::1]:8080" --ipv6 --noreload --no-color
```

Si Windows bloquea la conexión local aunque Django haya iniciado, ejecuta una sola
vez `HABILITAR_ACCESO_LOCAL.cmd`, acepta la confirmación de administrador y vuelve
a abrir `INICIAR_H2OPTIMA.cmd`. La regla creada permite únicamente el ejecutable
del proyecto, el puerto 8080 y tráfico local entre `127.0.0.1` y `127.0.0.1`.

Rutas disponibles:

- Acceso institucional: <http://[::1]:8080/cuenta/acceso/>
- Panel protegido de jefatura: <http://[::1]:8080/cuenta/jefatura/>
- Aplicación protegida: <http://[::1]:8080/pronostico/>
- Metodología e historial: <http://[::1]:8080/metodologia/>
- Administración Django: <http://[::1]:8080/admin/>
- Salud de la API: <http://[::1]:8080/api/v1/health/>

### Crear la primera cuenta de jefe

La primera cuenta de jefatura se crea una sola vez desde la terminal. Usa el
correo institucional como nombre de usuario:

```powershell
.\.venv\Scripts\python.exe backend\manage.py create_h2optima_boss --email jefe@jiquilpan.gob.mx --first-name "Nombre" --last-name "Apellidos"
```

Después selecciona **Jefe** en la pantalla de acceso. Desde su panel podrá crear
trabajadores, generar o restablecer credenciales, bloquear cuentas y consultar
la actividad de cada persona. Los trabajadores no pueden registrarse por sí
mismos ni abrir el panel de jefatura.

Para consultar las cuentas guardadas en PostgreSQL desde la terminal:

```powershell
.\.venv\Scripts\python.exe backend\manage.py list_h2optima_users
```

La tabla física es `auth_user`. La columna `password` contiene únicamente un
hash irreversible y su estructura está documentada en
[`database/schema/USUARIOS.md`](database/schema/USUARIOS.md).

Los datos permanecen en el servicio de Windows `postgresql-x64-18` y pueden
consultarse con pgAdmin 4 en `localhost:5433`.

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

Las contraseñas de los trabajadores se almacenan únicamente mediante el hash
seguro de Django y nunca aparecen en la bitácora. La contraseña inicial sigue la
regla solicitada para el prototipo (`ApellidoPaterno@`) y solo se muestra al jefe
al crearla o restablecerla. El panel registra accesos, consultas, pronósticos y
cambios de cuentas con fecha, resultado e IP. En una implantación gubernamental
debe exigirse el cambio de contraseña en el primer acceso.

## Flujo de colaboración

1. Actualizar `main` y crear una rama: `git switch -c feature/nombre-corto`.
2. Realizar un cambio pequeño y verificable.
3. Ejecutar las pruebas y el analizador de código.
4. Crear un commit claro, por ejemplo: `feat: agrega historial por zona`.
5. Subir la rama y abrir un pull request para revisión.

Las reglas completas están en [CONTRIBUTING.md](CONTRIBUTING.md).

## Estado y siguientes pasos

La versión actual es un **prototipo funcional para demostración escolar**. Los
siguientes incrementos recomendados son cambio obligatorio de contraseña,
incorporación de datos oficiales validados, monitoreo continuo del modelo y optimización del
plan de tandeo con restricciones hidráulicas reales.

## Equipo

- José de Jesús Téllez Olloqui — backend, integración, IA y documentación.
- Diego Lomelí — frontend, validación funcional y apoyo en gestión del proyecto.

## Uso responsable

Repositorio público de uso académico. Cualquier uso operativo requiere revisión
de seguridad, validación de datos, evaluación hidráulica y autorización formal
del organismo responsable del agua potable.
