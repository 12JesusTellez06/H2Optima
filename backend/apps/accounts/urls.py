from django.urls import path

from .views import (
    AccessView,
    BossActivityView,
    BossDashboardView,
    BossTodayForecastsView,
    BossWorkerCreateView,
    BossWorkerDetailView,
    BossWorkerForecastsView,
    BossWorkersView,
    InstitutionalLogoutView,
)

app_name = "accounts"

urlpatterns = [
    path("acceso/", AccessView.as_view(), name="access"),
    path("jefatura/", BossDashboardView.as_view(), name="boss_dashboard"),
    path("jefatura/personal/", BossWorkersView.as_view(), name="boss_workers"),
    path(
        "jefatura/personal/nuevo/",
        BossWorkerCreateView.as_view(),
        name="boss_worker_create",
    ),
    path(
        "jefatura/personal/<int:pk>/",
        BossWorkerDetailView.as_view(),
        name="boss_worker_detail",
    ),
    path(
        "jefatura/personal/<int:pk>/pronosticos/",
        BossWorkerForecastsView.as_view(),
        name="boss_worker_forecasts",
    ),
    path("jefatura/actividad/", BossActivityView.as_view(), name="boss_activity"),
    path(
        "jefatura/pronosticos/hoy/",
        BossTodayForecastsView.as_view(),
        name="boss_forecasts_today",
    ),
    path("cerrar-sesion/", InstitutionalLogoutView.as_view(), name="logout"),
]
