from django.db import models


class Message(models.Model):
    """Historial de cada mensaje de WhatsApp que H2Optima intentó enviar."""

    class Kind(models.TextChoices):
        DAILY_REPORT = "reporte_diario", "Reporte de hoy (trabajador → jefe)"
        ZONE_ASSIGNMENT = "zona_del_dia", "Zona del día (jefe → trabajador)"
        DIRECT = "mensaje_directo", "Mensaje de jefatura (jefe → trabajador)"

    class Status(models.TextChoices):
        SENT = "enviado", "Enviado por WhatsApp"
        SIMULATED = "simulado", "Simulado (sin WhatsApp conectado)"
        FAILED = "fallido", "No se pudo enviar"

    kind = models.CharField(max_length=20, choices=Kind.choices)
    sender_id = models.PositiveBigIntegerField("id del remitente")
    sender_name = models.CharField(max_length=200)
    sender_role = models.CharField(max_length=20)
    recipient_id = models.PositiveBigIntegerField("id del destinatario", null=True, blank=True)
    recipient_name = models.CharField(max_length=200)
    phone = models.CharField("número de WhatsApp", max_length=20)
    zone_code = models.CharField(max_length=16, blank=True)
    zone_name = models.CharField(max_length=120, blank=True)
    text = models.TextField("texto enviado")
    status = models.CharField(max_length=12, choices=Status.choices)
    error = models.CharField(max_length=300, blank=True)
    whatsapp_id = models.CharField("id del mensaje en WhatsApp", max_length=120, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-created_at",)
        indexes = (
            models.Index(fields=("sender_id", "-created_at")),
            models.Index(fields=("recipient_id", "-created_at")),
        )
        verbose_name = "mensaje de WhatsApp"
        verbose_name_plural = "mensajes de WhatsApp"

    def __str__(self):
        return f"{self.get_kind_display()} · {self.recipient_name} · {self.status}"
