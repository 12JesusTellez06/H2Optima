from django.urls import path

from . import views

urlpatterns = [
    path("health/", views.HealthView.as_view(), name="health"),
    path("auth/login/", views.LoginView.as_view(), name="login"),
    path("auth/logout/", views.LogoutView.as_view(), name="logout"),
    path("auth/me/", views.MeView.as_view(), name="me"),
    path("auth/renovar/", views.RefreshTokenView.as_view(), name="refresh"),
    path("contactos/mi-jefe/", views.MyBossContactView.as_view(), name="my-boss"),
    path("resumen/", views.SummaryView.as_view(), name="summary"),
    path("trabajadores/", views.WorkerListCreateView.as_view(), name="workers"),
    path("trabajadores/<int:pk>/", views.WorkerDetailView.as_view(), name="worker-detail"),
    path(
        "trabajadores/<int:pk>/whatsapp/",
        views.WorkerWhatsAppView.as_view(),
        name="worker-whatsapp",
    ),
    path("trabajadores/<int:pk>/estado/", views.WorkerStatusView.as_view(), name="worker-status"),
    path(
        "trabajadores/<int:pk>/contrasena/",
        views.WorkerPasswordView.as_view(),
        name="worker-password",
    ),
    path("actividad/", views.ActivityView.as_view(), name="activity"),
]
