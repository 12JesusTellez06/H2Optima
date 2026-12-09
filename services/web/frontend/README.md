# Estructura de la interfaz

La interfaz pertenece al servicio `web` y obtiene los datos de los microservicios.

## Páginas activas

| Ruta | Plantilla | Propósito |
|---|---|---|
| `/` | redirección | Envía al usuario a Pronóstico. |
| `/cuenta/acceso/` | `accounts/access.html` | Separa el inicio de sesión de Trabajador y Jefe. |
| `/cuenta/jefatura/` | `accounts/boss_dashboard.html` | Controla personal, credenciales y bitácora. |
| `/pronostico/` | `dashboard/index.html` | Solicita estimaciones automáticas o manuales y muestra el resultado. |
| `/metodologia/` | `dashboard/methodology.html` | Explica el modelo y muestra todos los días del historial. |

## Separación interna

- `templates/`: estructura HTML de las páginas activas.
- `static/css/`: estilos responsivos y componentes.
- `static/js/`: formulario, llamada a la API y actualización de resultados.
- `static/img/`: logotipo y fotografía local con su atribución.
- `components/`: inventario breve de los componentes activos.

El mapa y el plan optimizado de tandeo pertenecen a incrementos futuros; no se
presentan como funciones terminadas. La autenticación institucional ya está
activa y protege las páginas operativas, la API de predicción y el panel de
jefatura mediante roles.

