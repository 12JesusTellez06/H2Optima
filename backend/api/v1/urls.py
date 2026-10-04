from django.http import JsonResponse
from django.urls import include, path


def health(request):
    return JsonResponse({"status": "ok", "service": "h2optima"})


urlpatterns = [
    path("health/", health, name="health"),
    path("predicciones/", include("apps.predictions.urls")),
]

