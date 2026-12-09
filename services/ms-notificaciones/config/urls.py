from django.urls import include, path

urlpatterns = [
    path("api/notificaciones/", include("notificaciones.urls")),
]
