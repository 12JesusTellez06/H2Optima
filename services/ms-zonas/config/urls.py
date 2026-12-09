from django.urls import include, path

urlpatterns = [
    path("api/zonas/", include("zonas.urls")),
]
