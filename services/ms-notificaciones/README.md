# ms-notificaciones

Microservicio de **mensajes por WhatsApp** usando WAHA (WhatsApp HTTP API).

- Tecnología: Django REST Framework · Base: `h2o_notificaciones`
- Ruta en el gateway: `/api/notificaciones/`
- Envía a través del contenedor `waha` (`devlikeapro/waha`), que abre WhatsApp Web
  con un celular vinculado por QR.

## Mensajes

| Mensaje | Quién lo envía | A quién | Contenido |
| --- | --- | --- | --- |
| **Reporte de hoy** | Trabajador (botón en *Pronóstico*) | Su jefe | Nombre, región, fecha, folios del día con demanda y presión, total y comentario. |
| **Zona del día** | Jefe (en el detalle de cada trabajador) | El trabajador | Zona que le toca, fecha e indicaciones. |

El jefe del trabajador es quien creó su cuenta; si no registró WhatsApp, se usa
cualquier jefe activo que sí lo tenga.

## API

| Método | Ruta | Quién | Descripción |
| --- | --- | --- | --- |
| `GET` | `reporte-diario/vista-previa/` | usuario | Texto exacto que se enviaría, sin enviarlo |
| `POST` | `reporte-diario/` | usuario | `{comentario}` → envía el reporte de hoy a su jefe |
| `POST` | `zona-del-dia/` | jefe | `{trabajador, zona, fecha?, nota?}` → avisa al trabajador |
| `GET` | `mensajes/?usuario=&alcance=hoy` | jefe / usuario | Historial (el trabajador solo ve los suyos) |
| `GET` | `resumen/` | jefe | Mensajes y reportes de hoy |
| `GET` | `whatsapp/estado/` | jefe | `WORKING`, `SCAN_QR_CODE`, `SIN_SESION`, `WAHA_APAGADO`… |
| `POST` | `whatsapp/iniciar/` | jefe | Crea/arranca la sesión de WAHA |
| `GET` | `whatsapp/qr/` | jefe | Imagen PNG del QR para vincular el celular |
| `POST` | `whatsapp/cerrar/` | jefe | Desvincula el celular |

Cada mensaje se guarda con su estado: **enviado**, **simulado** (`NOTIF_MODO=simulado`)
o **fallido** (con el motivo). Todo queda también en la bitácora de ms-usuarios.

| Archivo | Qué hace |
| --- | --- |
| `notificaciones/waha.py` | Peticiones HTTP a WAHA: `check-exists`, `sendText`, sesión y QR. |
| `notificaciones/texts.py` | Redacta los mensajes con formato de WhatsApp. |
| `notificaciones/clients.py` | Pide datos a ms-usuarios, ms-zonas y ms-pronosticos. |
| `notificaciones/views.py` | Endpoints, envío y registro del historial. |

Pruebas: `python manage.py test --settings=config.settings_test`
