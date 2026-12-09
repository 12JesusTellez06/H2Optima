<p align="center">
  <img src="services/web/frontend/static/img/h2optima-logo.png" alt="Logotipo de H2Optima" width="180">
</p>

<h1 align="center">H2Optima Jiquilpan</h1>

<p align="center">
  Sistema de predicción de demanda y apoyo a la planeación de agua potable<br>
  para Jiquilpan de Juárez, Michoacán · <strong>arquitectura de microservicios</strong>.
</p>

<p align="center">
  <img alt="Python" src="https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white">
  <img alt="Django" src="https://img.shields.io/badge/Django-5.2-092E20?logo=django&logoColor=white">
  <img alt="FastAPI" src="https://img.shields.io/badge/FastAPI-ms--ia-009688?logo=fastapi&logoColor=white">
  <img alt="PostgreSQL" src="https://img.shields.io/badge/PostgreSQL-16-4169E1?logo=postgresql&logoColor=white">
  <img alt="Docker" src="https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white">
  <img alt="Estado" src="https://img.shields.io/badge/estado-prototipo%20funcional-00A88F">
</p>

![Panorámica de Jiquilpan](services/web/frontend/static/img/jiquilpan-panoramica.jpg)

## Descripción

H2Optima estima la demanda diaria de agua de diez colonias de Jiquilpan con un
modelo XGBoost. Los trabajadores generan pronósticos de su región y la jefatura
administra cuentas, supervisa resultados y consulta la bitácora.

Además, los trabajadores envían su **reporte de hoy** al jefe por WhatsApp y el
jefe avisa a cada trabajador **qué zona le toca**, usando WAHA (WhatsApp HTTP API).

El sistema está dividido en **seis microservicios independientes** que se
comunican por HTTP con tokens JWT. Cada uno tiene su propio código, sus propias
dependencias, su propio contenedor y —cuando guarda datos— su propia base de datos.

Los datos de demostración son sintéticos y están identificados como tales. El
proyecto **no controla válvulas ni sustituye decisiones del organismo operador**.

## Arquitectura

```mermaid
flowchart LR
    N([Navegador]) -->|:8080| G[gateway<br/>nginx]
    G -->|/| W[web<br/>portal Django]
    G -->|/api/usuarios/| U[ms-usuarios<br/>Django REST]
    G -->|/api/zonas/| Z[ms-zonas<br/>Django REST]
    G -->|/api/pronosticos/| P[ms-pronosticos<br/>Django REST]
    G -->|/api/ia/| I[ms-ia<br/>FastAPI + XGBoost]
    G -->|/api/notificaciones/| NT[ms-notificaciones<br/>Django REST]
    NT -->|sendText| WA[waha<br/>WhatsApp HTTP API]
    WA -.-> CEL([WhatsApp del jefe<br/>y trabajadores])

    W --> U & Z & P & NT
    NT -->|nombre, jefe, número| U
    NT -->|folios de hoy| P
    P -->|1. variables| Z
    P -->|2. predicción| I
    P -->|3. bitácora| U
    U -->|valida región| Z

    U --- DU[(h2o_usuarios)]
    Z --- DZ[(h2o_zonas)]
    P --- DP[(h2o_pronosticos)]
    NT --- DN[(h2o_notificaciones)]
    I --- M[[ml/artifacts<br/>modelo .joblib]]
```

| Servicio | Tecnología | Responsabilidad | Base de datos |
| --- | --- | --- | --- |
| `gateway` | nginx | Única puerta de entrada; reparte las rutas y sirve CSS/JS/imágenes. | — |
| `web` | Django | Páginas del portal (acceso, pronóstico, metodología, jefatura). Guarda la sesión en una cookie firmada. | — |
| `ms-usuarios` | Django REST | Cuentas, roles jefe/trabajador, credenciales institucionales, **emisión de JWT** y bitácora central. | `h2o_usuarios` |
| `ms-zonas` | Django REST | 10 colonias reales, telemetría, incidencias, clima (Open-Meteo) y cálculo automático de las variables. | `h2o_zonas` |
| `ms-pronosticos` | Django REST | Orquesta el pronóstico (ms-zonas → ms-ia), lo guarda con folio y lo consulta por día o trabajador. | `h2o_pronosticos` |
| `ms-ia` | FastAPI | Carga el modelo XGBoost una sola vez y responde predicciones. No guarda datos. | — |
| `ms-notificaciones` | Django REST | WhatsApp: reporte de hoy (trabajador → jefe), zona del día (jefe → trabajador), historial y vinculación por QR. | `h2o_notificaciones` |
| `waha` | devlikeapro/waha | Abre WhatsApp Web con el celular vinculado y expone una API REST para enviar mensajes. | volumen de sesión |
| `postgres` | PostgreSQL 16 | Un contenedor con **una base por microservicio**; ningún servicio lee la base de otro. | — |

### Cómo viaja un pronóstico

1. El trabajador elige zona y fecha en `web` y pulsa **Generar pronóstico**.
2. `web` reenvía la petición a `ms-pronosticos` con el token JWT de la sesión.
3. `ms-pronosticos` comprueba que la zona sea la región del trabajador.
4. Pide a `ms-zonas` las 11 variables (clima, tanque, suministro, incidencias, consumos previos).
5. Envía esas variables a `ms-ia`, que devuelve la demanda, el intervalo y la presión.
6. Guarda el resultado con folio en `h2o_pronosticos` y registra la acción en la bitácora de `ms-usuarios`.

### Mensajes de WhatsApp

| Mensaje | Dónde | Qué hace |
| --- | --- | --- |
| **Reporte de hoy** | Página *Pronóstico* del trabajador, sección «Reporte de hoy» | Muestra la vista previa (nombre, región, fecha, folios del día con demanda y presión, total y comentario) y la envía al WhatsApp de su jefe. |
| **Zona del día** | Jefatura → Personal → *Ver y editar* de cada trabajador | El jefe elige la zona, el día e indicaciones; se envía al WhatsApp del trabajador y, si se marca, se asigna como su región. |
| **Panel WhatsApp** | Jefatura → *WhatsApp* | Vincula el celular con QR, guarda el número del jefe, muestra quién ya envió su reporte y el historial de mensajes. |

### Seguridad entre servicios

- Solo `ms-usuarios` **emite** tokens JWT (HS256, 8 horas). Los demás servicios solo los **validan**
  con el secreto compartido `JWT_SECRET`.
- El token lleva id, nombre, rol y región. Si el jefe cambia la región o el rol, el portal pide un
  token nuevo automáticamente.
- Bloquear una cuenta es inmediato: el portal consulta `ms-usuarios` en cada página.
- El token nunca llega al JavaScript del navegador: vive en una cookie firmada `HttpOnly`.
- Las contraseñas se guardan con el hash de Django y nunca aparecen en la bitácora.

## Estructura del repositorio

```text
H2Optima/
├── docker-compose.yml        # Los 9 contenedores y cómo se conectan
├── .env.example              # Variables de configuración (copiar a .env)
├── INICIAR_H2OPTIMA.cmd      # Doble clic: construye, inicia y abre el navegador
├── DETENER_H2OPTIMA.cmd      # Doble clic: detiene todo (los datos se conservan)
├── gateway/nginx.conf        # Reglas del API Gateway
├── services/
│   ├── ms-usuarios/          # Django REST · usuarios, JWT y bitácora
│   ├── ms-zonas/             # Django REST · colonias, telemetría y clima
│   ├── ms-pronosticos/       # Django REST · orquestación y folios
│   ├── ms-ia/                # FastAPI · modelo XGBoost
│   ├── ms-notificaciones/    # Django REST · WhatsApp con WAHA
│   └── web/                  # Django · portal
│       └── frontend/         # Plantillas HTML, CSS, JavaScript e imágenes
├── database/                 # Creación de las bases por servicio y documentación
├── ml/                       # Modelo entrenado (artifacts/) y su reconstrucción
├── data/                     # Dataset sintético de entrenamiento
└── scripts/                  # Inicio en Windows, alta de jefe y migración de datos
```

Cada carpeta de `services/` es un proyecto completo con su `Dockerfile`,
`requirements.txt`, código, migraciones y pruebas.

## Requisitos

- Windows 10/11 con **Docker Desktop** (motor en *Engine running*).
- Git y Visual Studio Code para programar.
- No hace falta instalar Python ni PostgreSQL para *ejecutar* el sistema: todo corre en contenedores.

## Ejecución

1. Abre Docker Desktop y espera a que diga **Engine running**.
2. Haz doble clic en **`INICIAR_H2OPTIMA.cmd`**. Con eso se abre todo:
   - Enciende Docker Desktop si está apagado y espera el motor.
   - La primera vez crea `.env` con contraseñas aleatorias y construye las imágenes (varios minutos).
   - Inicia los 9 contenedores y espera a que estén sanos.
   - Abre **una ventana de registros por microservicio** (ms-usuarios, ms-zonas,
     ms-pronosticos, ms-ia, ms-notificaciones y web). Cerrarlas no apaga nada.
   - Abre el navegador en el portal, el panel de WhatsApp y la documentación de la IA.
   - Abre el proyecto en Visual Studio Code.
3. Para detenerlo: doble clic en **`DETENER_H2OPTIMA.cmd`** (también cierra las ventanas de registros).

Equivalente desde PowerShell:

```powershell
docker compose up -d --build   # iniciar
docker compose ps              # estado de cada microservicio
docker compose logs -f ms-ia   # registros de un servicio
docker compose down            # detener
```

### Cuentas para probar

Con H2Optima encendido, haz doble clic en **`USUARIOS_DE_PRUEBA.cmd`**. Trae los
usuarios y pronósticos de la versión anterior y muestra cada cuenta con su correo,
su región y la contraseña que genera el sistema (`ApellidoPaterno@`). También deja
poner una contraseña nueva al jefe si no la recuerdas.

### Primer jefe

```powershell
.\scripts\crear_jefe.ps1 -Email jefe@jiquilpan.gob.mx -Nombre "José de Jesús" -Apellidos "Téllez Olloqui"
```

La terminal pide la contraseña dos veces. Después entra con el selector **Jefe**
y crea a los trabajadores desde **Nueva cuenta**.

### Vincular WhatsApp (una sola vez)

1. Entra como jefe → **WhatsApp** → **Iniciar sesión y mostrar QR**.
2. En el celular de la jefatura: WhatsApp → ⋮ → **Dispositivos vinculados** → **Vincular un dispositivo** y escanea el QR.
3. Guarda tu número en «Número para recibir reportes».
4. Registra el WhatsApp de cada trabajador en su ficha (*Ver y editar*).

La vinculación se conserva en el volumen `h2optima_waha_sessions`. Para probar sin
celular usa `NOTIF_MODO=simulado` en `.env`: los mensajes se guardan pero no salen.

### Traer los datos de la versión anterior (opcional, una sola vez)

Si ya tenías usuarios y pronósticos en PostgreSQL 18 (puerto 5433), con los
contenedores encendidos ejecuta:

```powershell
.\.venv-windows\Scripts\python.exe scripts\migrar_datos_monolito.py
```

Copia usuarios (conservan su contraseña), perfiles, bitácora y pronósticos a las
nuevas bases. Hazlo **antes** de crear un jefe nuevo.

## Direcciones

| Dirección | Contenido |
| --- | --- |
| <http://localhost:8080/> | Portal (acceso de trabajador y jefe) |
| <http://localhost:8080/api/ia/docs> | Documentación interactiva de ms-ia (FastAPI/Swagger) |
| <http://localhost:8080/gateway/health> | Estado del gateway |
| <http://localhost:3001/dashboard> | Panel propio de WAHA (usuario `admin`, contraseña `WAHA_DASHBOARD_PASSWORD` de `.env`) |
| `localhost:5434` | PostgreSQL para pgAdmin (usuario y contraseña en `.env`) |

## API de los microservicios

Todas las rutas (excepto `health` y `login`) requieren `Authorization: Bearer <token>`.

**ms-usuarios** — `/api/usuarios/`

| Método | Ruta | Descripción |
| --- | --- | --- |
| `POST` | `auth/login/` | `{email, password, rol}` → token JWT y datos del usuario |
| `GET` | `auth/me/` | Usuario actual (falla si la cuenta está bloqueada) |
| `POST` | `auth/renovar/` | Token nuevo con rol y región actuales |
| `PATCH` | `auth/me/` | `{whatsapp}` → el usuario guarda su número |
| `GET` | `contactos/mi-jefe/` | Jefe y WhatsApp al que el trabajador manda su reporte |
| `POST` | `auth/logout/` | Registra el cierre de sesión |
| `GET/POST` | `trabajadores/` | Listar (con `?buscar=`) o crear trabajador · jefe |
| `GET/PATCH` | `trabajadores/<id>/` | Consultar o editar · jefe |
| `POST` | `trabajadores/<id>/estado/` | Bloquear / activar · jefe |
| `POST` | `trabajadores/<id>/contrasena/` | Nueva contraseña temporal · jefe |
| `GET/POST` | `actividad/` | Leer bitácora (jefe) o registrar una acción (servicios) |
| `GET` | `resumen/` | Totales para el panel · jefe |

**ms-zonas** — `/api/zonas/`

| Método | Ruta | Descripción |
| --- | --- | --- |
| `GET` | `zonas/` · `zonas/<clave>/` | Catálogo de colonias |
| `GET` | `zonas/<clave>/variables/?fecha=` | Las 11 variables automáticas para el modelo |
| `GET` | `calendario/` | Fechas mínima y máxima pronosticables |
| `GET` | `historial/` | Consumo y nivel medio por día |

**ms-pronosticos** — `/api/pronosticos/`

| Método | Ruta | Descripción |
| --- | --- | --- |
| `POST` | `demanda/` | Genera y guarda un pronóstico (`modo`: automático o manual) |
| `GET` | `modelo/` | Estado del modelo (consulta a ms-ia) |
| `GET` | `registros/?alcance=hoy` · `?usuario=<id>` | Pronósticos para jefatura |
| `GET` | `registros/mios/?alcance=hoy` | Pronósticos del propio usuario (para su reporte) |
| `GET` | `registros/<folio>/` | Un pronóstico |
| `GET` | `resumen/` | Totales por día y por trabajador · jefe |

**ms-ia** — `/api/ia/`

| Método | Ruta | Descripción |
| --- | --- | --- |
| `GET` | `modelo` | Métricas, versión, zonas y variables del modelo |
| `POST` | `predecir` | Demanda estimada a partir de las variables |
| `GET` | `docs` | Swagger generado por FastAPI |

**ms-notificaciones** — `/api/notificaciones/`

| Método | Ruta | Descripción |
| --- | --- | --- |
| `GET` | `reporte-diario/vista-previa/` | Texto del reporte de hoy sin enviarlo |
| `POST` | `reporte-diario/` | Envía el reporte de hoy al WhatsApp del jefe |
| `POST` | `zona-del-dia/` | `{trabajador, zona, fecha, nota}` → avisa al trabajador · jefe |
| `GET` | `mensajes/` · `resumen/` | Historial y reportes recibidos hoy |
| `GET/POST` | `whatsapp/estado/` · `iniciar/` · `qr/` · `cerrar/` | Sesión de WAHA y QR · jefe |

## Inteligencia artificial

El modelo vive en `ml/artifacts/` y se monta en `ms-ia` como volumen de solo
lectura: para cambiarlo basta reemplazar los archivos y ejecutar
`docker compose restart ms-ia`.

| Métrica (datos sintéticos de prueba) | Resultado |
| --- | ---: |
| R² | 0.9519 |
| MAPE | 2.854 % |
| MAE | 31.892 m³ |
| RMSE | 40.545 m³ |

Estas métricas demuestran el funcionamiento técnico; no equivalen a una
validación con datos oficiales de consumo.

## Pruebas

Cada microservicio se prueba por separado (las bases se simulan con SQLite y
los demás servicios con respuestas falsas):

```powershell
cd services\ms-usuarios
python manage.py test --settings=config.settings_test
```

| Servicio | Pruebas |
| --- | ---: |
| ms-usuarios | 17 |
| ms-zonas | 9 |
| ms-pronosticos | 9 |
| ms-notificaciones | 12 |
| web | 18 |
| ms-ia | 12 |

GitHub Actions ejecuta las pruebas de los seis servicios, `ruff` y la
validación de `docker-compose.yml` en cada cambio a `main`.

## Gestión del proyecto en Jira

La planeación y el seguimiento se realizan en el tablero de
[H2Optima Jiquilpan en Jira](https://h2optima-jiquilpan.atlassian.net/jira/software/projects/TAREA/boards/1).
Las actividades usan la clave `TAREA-#`, se agrupan en sprints y se dividen en
subtareas con responsable, prioridad, dificultad y fecha.

## Colaboración

1. Actualizar `main` y crear una rama: `git switch -c feature/nombre-corto`.
2. Cambiar **un solo microservicio** por rama cuando sea posible.
3. Ejecutar las pruebas del servicio modificado.
4. Commit claro, por ejemplo: `feat(ms-zonas): agrega filtro por colonia`.
5. Abrir un pull request para revisión.

Las reglas completas están en [CONTRIBUTING.md](CONTRIBUTING.md).

## Siguientes pasos

- Mejorar el modelo de machine learning y versionarlo en `ms-ia`.
- Avisos automáticos por WhatsApp ante presión alta o fugas.
- Optimizador del plan de tandeo con restricciones hidráulicas.
- Cambio obligatorio de contraseña en el primer acceso.

## Equipo

- José de Jesús Téllez Olloqui — backend, microservicios, IA y documentación.
- Diego Lomelí — frontend, validación funcional y apoyo en gestión del proyecto.

## Uso responsable

Repositorio público de uso académico. Cualquier uso operativo requiere revisión
de seguridad, validación de datos, evaluación hidráulica y autorización formal
del organismo responsable del agua potable.
