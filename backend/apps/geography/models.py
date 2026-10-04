from django.db import models


class Zone(models.Model):
    class Priority(models.IntegerChoices):
        STANDARD = 1, "Estándar"
        PREFERENTIAL = 2, "Preferente"
        CRITICAL = 3, "Crítica"

    code = models.CharField("clave operativa", max_length=16, unique=True)
    name = models.CharField("nombre", max_length=120, unique=True)
    settlement_type = models.CharField("tipo de asentamiento", max_length=40)
    postal_code = models.CharField("código postal", max_length=5, blank=True)
    service_priority = models.PositiveSmallIntegerField(
        "prioridad de servicio", choices=Priority.choices, default=Priority.STANDARD
    )
    official_reference = models.URLField("fuente pública", blank=True)
    is_active = models.BooleanField("activa", default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("name",)
        verbose_name = "zona"
        verbose_name_plural = "zonas"

    def __str__(self):
        return self.name
