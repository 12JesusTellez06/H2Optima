from django.urls import include, path

urlpatterns = [
    path("api/pronosticos/", include("pronosticos.urls")),
]
