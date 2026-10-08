from django.urls import path

from .views import ForecastView, HomeRedirectView, MethodologyView

app_name = "dashboard"

urlpatterns = [
    path("", HomeRedirectView.as_view(), name="home"),
    path("pronostico/", ForecastView.as_view(), name="forecast"),
    path("metodologia/", MethodologyView.as_view(), name="methodology"),
]
