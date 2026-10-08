from django.urls import path

from .views import AccessView, BossDashboardView, InstitutionalLogoutView

app_name = "accounts"

urlpatterns = [
    path("acceso/", AccessView.as_view(), name="access"),
    path("jefatura/", BossDashboardView.as_view(), name="boss_dashboard"),
    path("cerrar-sesion/", InstitutionalLogoutView.as_view(), name="logout"),
]
