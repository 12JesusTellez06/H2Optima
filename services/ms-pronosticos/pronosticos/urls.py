from django.urls import path

from . import views

urlpatterns = [
    path("health/", views.HealthView.as_view(), name="health"),
    path("modelo/", views.ModelStatusView.as_view(), name="model-status"),
    path("demanda/", views.DemandForecastView.as_view(), name="demand"),
    path("registros/", views.ForecastListView.as_view(), name="forecasts"),
    path("registros/mios/", views.MyForecastsView.as_view(), name="my-forecasts"),
    path("registros/<int:pk>/", views.ForecastDetailView.as_view(), name="forecast-detail"),
    path("resumen/", views.SummaryView.as_view(), name="summary"),
]
