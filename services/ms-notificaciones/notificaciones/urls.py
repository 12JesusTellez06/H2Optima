from django.urls import path

from . import views

urlpatterns = [
    path("health/", views.HealthView.as_view(), name="health"),
    path("reporte-diario/", views.DailyReportView.as_view(), name="daily-report"),
    path(
        "reporte-diario/vista-previa/",
        views.DailyReportPreviewView.as_view(),
        name="daily-report-preview",
    ),
    path("zona-del-dia/", views.ZoneOfTheDayView.as_view(), name="zone-of-the-day"),
    path("mensaje-directo/", views.DirectMessageView.as_view(), name="direct-message"),
    path("mensajes/", views.MessageListView.as_view(), name="messages"),
    path("resumen/", views.SummaryView.as_view(), name="summary"),
    path("whatsapp/estado/", views.WhatsAppStatusView.as_view(), name="whatsapp-status"),
    path("whatsapp/iniciar/", views.WhatsAppStartView.as_view(), name="whatsapp-start"),
    path("whatsapp/qr/", views.WhatsAppQRView.as_view(), name="whatsapp-qr"),
    path("whatsapp/cerrar/", views.WhatsAppLogoutView.as_view(), name="whatsapp-logout"),
]
