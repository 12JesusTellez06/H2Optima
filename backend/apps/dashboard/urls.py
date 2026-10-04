from django.urls import path
from django.views.generic import RedirectView

from .views import ForecastView, MethodologyView

app_name = "dashboard"

urlpatterns = [
    path("", RedirectView.as_view(pattern_name="dashboard:forecast"), name="home"),
    path("pronostico/", ForecastView.as_view(), name="forecast"),
    path("metodologia/", MethodologyView.as_view(), name="methodology"),
]
