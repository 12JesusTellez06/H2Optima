from django.urls import path

from . import views

urlpatterns = [
    path("health/", views.HealthView.as_view(), name="health"),
    path("zonas/", views.ZoneListView.as_view(), name="zones"),
    path("zonas/<str:code>/", views.ZoneDetailView.as_view(), name="zone-detail"),
    path("zonas/<str:code>/variables/", views.ZoneFeaturesView.as_view(), name="zone-features"),
    path("calendario/", views.CalendarView.as_view(), name="calendar"),
    path("historial/", views.HistoryView.as_view(), name="history"),
]
