from django.urls import include, path

from . import views

accounts_patterns = (
    [
        path("acceso/", views.access, name="access"),
        path("cerrar-sesion/", views.logout, name="logout"),
        path("sesion/", views.session_status, name="session_status"),
        path("jefatura/", views.boss_dashboard, name="boss_dashboard"),
        path("jefatura/personal/", views.boss_workers, name="boss_workers"),
        path("jefatura/personal/nuevo/", views.boss_worker_create, name="boss_worker_create"),
        path("jefatura/personal/<int:pk>/", views.boss_worker_detail, name="boss_worker_detail"),
        path(
            "jefatura/personal/<int:pk>/pronosticos/",
            views.boss_worker_forecasts,
            name="boss_worker_forecasts",
        ),
        path("jefatura/actividad/", views.boss_activity, name="boss_activity"),
        path("jefatura/whatsapp/", views.boss_whatsapp, name="boss_whatsapp"),
        path("jefatura/whatsapp/qr.png", views.boss_whatsapp_qr, name="boss_whatsapp_qr"),
        path(
            "jefatura/pronosticos/hoy/",
            views.boss_forecasts_today,
            name="boss_forecasts_today",
        ),
    ],
    "accounts",
)

dashboard_patterns = (
    [
        path("", views.home, name="home"),
        path("pronostico/", views.forecast, name="forecast"),
        path("metodologia/", views.methodology, name="methodology"),
        path("reporte/", views.report, name="report"),
        path("reporte/whatsapp-qr.png", views.operator_whatsapp_qr, name="report_qr"),
    ],
    "dashboard",
)

urlpatterns = [
    path("cuenta/", include(accounts_patterns)),
    path("portal-api/modelo/", views.portal_model_status, name="portal-model"),
    path("portal-api/demanda/", views.portal_forecast, name="portal-forecast"),
    path(
        "portal-api/reporte/vista-previa/",
        views.portal_report_preview,
        name="portal-report-preview",
    ),
    path("portal-api/reporte/", views.portal_report_send, name="portal-report"),
    path("", include(dashboard_patterns)),
]
