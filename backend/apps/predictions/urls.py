from django.urls import path

from .views import DemandPredictionAPIView, ModelStatusAPIView

app_name = "predictions"

urlpatterns = [
    path("modelo/", ModelStatusAPIView.as_view(), name="model-status"),
    path("demanda/", DemandPredictionAPIView.as_view(), name="demand"),
]
