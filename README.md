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

## Descarga e inicio rápido

> Solo necesitas **Windows 10/11** con **[Docker Desktop](https://www.docker.com/products/docker-desktop/)** abierto. No hace falta instalar Python ni PostgreSQL.

1. Descarga el proyecto:
   - **Sin Git:** botón verde **Code → Download ZIP** y descomprímelo, o
   - **Con Git:** `git clone https://github.com/12JesusTellez06/H2Optima.git`
2. Abre la carpeta y haz **doble clic en `INICIAR_H2OPTIMA.cmd`**.
   La primera vez construye todo (varios minutos) y crea `.env` con claves aleatorias.
3. Se abre el navegador en <http://127.0.0.1:8080> (operador) y <http://localhost:8080> (jefatura).
4. Crea el primer jefe con `scripts\crear_jefe.ps1` (ver [Primer jefe](#primer-jefe)) y, desde
   Jefatura → **Nueva cuenta**, a los trabajadores.

Para apagarlo: doble clic en **`DETENER_H2OPTIMA.cmd`** (los datos se conservan).

## Verlo en internet (Render, gratis)

H2Optima también se puede publicar gratis en [Render](https://render.com) con el archivo
[`render.yaml`](render.yaml):

1. Abre <https://render.com/deploy?repo=https://github.com/12JesusTellez06/H2Optima> y entra con tu cuenta de GitHub.
2. Escribe la contraseña que tendrán las cuentas de demostración (`DEMO_PASSWORD`) y pulsa **Deploy Blueprint**.
3. Render construye tres servicios gratuitos (unos 10 minutos la primera vez):
   - `h2optima-jiquilpan`: portal y microservicios en un contenedor (`deploy/render/Dockerfile.app`);
   - `h2optima-jiquilpan-ia`: el modelo XGBoost (`deploy/render/Dockerfile.ia`);
   - `h2optima-jiquilpan-waha`: WhatsApp (WAHA con el motor NOWEB, sin navegador).
4. Entra a la dirección de `h2optima-jiquilpan` (termina en `.onrender.com`) con:
   - jefe: `jefe@jiquilpan.gob.mx`
   - operador: `operador@jiquilpan.gob.mx` (región Arboledas)

5. Como jefe, entra a **WhatsApp → Vincular y mostrar QR** y escanéalo con el celular de jefatura.

Diferencias con la versión local: cada microservicio usa SQLite en lugar de PostgreSQL. Con
`KEEP_AWAKE=1-5 07-21` la app se mantiene despierta de lunes a viernes de 7 a 21 h; fuera de ese
horario Render la duerme tras 15 minutos sin visitas, los datos vuelven al estado inicial y la
vinculación de WhatsApp se pierde (hay que escanear el QR otra vez).

## Funciones principales

| Para el trabajador (operador) | Para el jefe (jefatura) |
| --- | --- |
| Pronóstico de demanda diaria de su colonia con XGBoost, intervalo de 95 % y presión de demanda. | Alta, edición, bloqueo y contraseñas de trabajadores, con región asignada. |
| **Tiempo con la llave abierta** para entregar el volumen pronosticado, con animación y hora de cierre. | Pestaña **Reporte**: quién ya reportó hoy, mensaje directo y «zona del día» a cada trabajador. |
| Pestaña **Reporte**: manda al jefe **todos sus tandeos de hoy o solo uno**, con vista previa estilo WhatsApp. | Panel **WhatsApp**: vincular el celular con QR, progreso de reportes e historial tipo chat. |
| Historial de sus mensajes con jefatura, agrupado por día. | Pronósticos del día, bitácora de actividad y detalle por trabajador. |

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
6. Calcula el **tiempo con la llave abierta** (ver abajo) y lo guarda junto con el resultado.
7. Guarda el folio en `h2o_pronosticos` y registra la acción en la bitácora de `ms-usuarios`.

### Tiempo con la llave abierta

Debajo de cada pronóstico aparece cuánto tiempo hay que dejar abierta la llave para
entregar la demanda estimada, con una animación de la válvula y el llenado del tanque.

```text
caudal de la colonia (m³/h) = consumo de los últimos 7 días ÷ horas de suministro de esos 7 días
tiempo con la llave abierta  = demanda pronosticada (m³) ÷ caudal de la colonia
```

- `ms-zonas` calcula el caudal real de cada colonia con su propia telemetría.
- `ms-pronosticos` devuelve `valvula`: horas y minutos, caudal en m³/h y L/s, rango con el
  intervalo de 95 %, comparación con el horario habitual y aviso si pasa de 24 h.
- El operador escribe la hora de apertura y el portal le dice a qué hora cerrar (incluso al día siguiente).
- En captura manual el caudal se aproxima con el promedio de 7 días ÷ horas de suministro capturadas.

![Tiempo con la llave abierta](docs/capturas/tiempo-llave-abierta.png)

### Mensajes de WhatsApp

| Mensaje | Dónde | Qué hace |
| --- | --- | --- |
| **Reporte de hoy** | Pestaña **Reporte** del trabajador | Dos opciones: **Todos mis tandeos** (todos los folios del día con su tiempo de llave y el total) o **Elegir uno** (solo el tandeo que escoja, con demanda, rango, presión y tiempo de llave). Vista previa dentro de un celular con formato de WhatsApp, comentario con botones rápidos y envío al WhatsApp de su jefe. |
| **Reporte del equipo** | Pestaña **Reporte** del jefe (sin salir del panel de operador) | Tarjeta por trabajador: si ya reportó hoy, su último mensaje, **Mandar mensaje** y **Avisar zona del día**. |
| **Zona del día** | Pestaña Reporte del jefe o Jefatura → Personal → *Ver y editar* | El jefe elige la zona, el día e indicaciones; se envía al trabajador y, si se marca, se asigna como su región. |
| **Mensaje directo** | Pestaña Reporte del jefe o ficha del trabajador | Texto libre al WhatsApp registrado del trabajador. |
| **Panel WhatsApp** | Jefatura → *WhatsApp* | Vincula el celular con QR, guarda el número del jefe (+52), muestra el progreso de reportes y el historial tipo chat con filtros. |

### Seguridad entre servicios

- Solo `ms-usuarios` **emite** tokens JWT (HS256, 8 horas). Los demás servicios solo los **validan**
  con el secreto compartido `JWT_SECRET`.
- El token lleva id, nombre, rol y región. Si el jefe cambia la región o el rol, el portal pide un
  token nuevo automáticamente.
- Bloquear una cuenta es inmediato: el portal consulta `ms-usuarios` en cada página.
- El token nunca llega al JavaScript del navegador: vive en una cookie firmada `HttpOnly`.
- Las contraseñas se guardan con el hash de Django y nunca aparecen en la bitácora.
- **Cada ventana con su propia sesión.** Cada inicio de sesión se abre en su propia ventana
  (`/c/1/`, `/c/2/`… con su propia cookie, ver `portal/slots.py`): se pueden abrir las ventanas
  que se quieran con jefe y operador al mismo tiempo, en local o en la página de Render, y
  **Salir** en una no cierra las demás. La página de acceso muestra las cuentas ya abiertas
  («Continuar →») y **+ Otra cuenta** abre un acceso nuevo en otra pestaña. Si en la misma pestaña-lugar se entra
  con otra cuenta, la pestaña anterior se detiene y avisa; el servidor rechaza (409) lo que
  intente enviar con la cuenta equivocada.
- CSS y JS llevan `?v=<huella del contenido>`, así el navegador siempre carga la versión nueva.

## Estructura del repositorio

```text
H2Optima/
├── docker-compose.yml        # Los 9 contenedores y cómo se conectan
├── .env.example              # Variables de configuración (copiar a .env)
├── INICIAR_H2OPTIMA.cmd      # Doble clic: construye, inicia y abre el navegador
├── DETENER_H2OPTIMA.cmd      # Doble clic: detiene todo (los datos se conservan)
├── USUARIOS_DE_PRUEBA.cmd    # Doble clic: muestra las cuentas y restablece la del jefe
├── SUBIR_A_GITHUB.cmd        # Doble clic: sube la rama actual a GitHub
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
├── docs/capturas/            # Imágenes usadas en este README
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
| <http://127.0.0.1:8080/> | Portal del **operador** (trabajador) |
| <http://localhost:8080/> | Portal de **jefatura** (misma app, sesión aparte) |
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
| `GET` | `zonas/<clave>/variables/?fecha=` | Las 11 variables automáticas para el modelo y el caudal de la colonia (`procedencia.operacion`) |
| `GET` | `calendario/` | Fechas mínima y máxima pronosticables |
| `GET` | `historial/` | Consumo y nivel medio por día |

**ms-pronosticos** — `/api/pronosticos/`

| Método | Ruta | Descripción |
| --- | --- | --- |
| `POST` | `demanda/` | Genera y guarda un pronóstico (`modo`: automático o manual) e incluye `valvula` (tiempo con la llave abierta) |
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
| `GET` | `reporte-diario/vista-previa/?folio=` | Texto del reporte sin enviarlo y lista de tandeos de hoy para elegir |
| `POST` | `reporte-diario/` | `{comentario, folio?}` → envía todos los tandeos de hoy, o solo `folio`, al WhatsApp del jefe |
| `POST` | `zona-del-dia/` | `{trabajador, zona, fecha, nota}` → avisa al trabajador · jefe |
| `POST` | `mensaje-directo/` | `{trabajador, texto}` → mensaje libre al WhatsApp del trabajador · jefe |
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
| ms-usuarios | 20 |
| ms-zonas | 9 |
| ms-pronosticos | 11 |
| ms-notificaciones | 23 |
| web | 32 |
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

Para subir tu rama sin escribir comandos: doble clic en **`SUBIR_A_GITHUB.cmd`**.
Las reglas completas están en [CONTRIBUTING.md](CONTRIBUTING.md).

## Siguientes pasos

- Mejorar el modelo de machine learning y versionarlo en `ms-ia`.
- Avisos automáticos por WhatsApp ante presión alta o fugas.
- Registrar el caudal medido de cada colonia para no depender solo del historial.
- Optimizador del plan de tandeo con restricciones hidráulicas.
- Cambio obligatorio de contraseña en el primer acceso.

## Equipo

- José de Jesús Téllez Olloqui — backend, microservicios, IA y documentación.
- Diego Lomelí — frontend, validación funcional y apoyo en gestión del proyecto.

## Uso responsable

Repositorio público de uso académico. Cualquier uso operativo requiere revisión
de seguridad, validación de datos, evaluación hidráulica y autorización formal
del organismo responsable del agua potable.
