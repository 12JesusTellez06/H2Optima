from django.db import models


class DailyIncidentAggregate(models.Model):
    class Source(models.TextChoices):
        CITIZEN = "CITIZEN", "Reporte ciudadano"
        IMPORT = "IMPORT", "Importación"
        SIMULATED = "SIMULATED", "Simulada"

    zone = models.ForeignKey(
        "geography.Zone", on_delete=models.PROTECT, related_name="incident_aggregates"
    )
    reported_on = models.DateField("fecha")
    leak_reports = models.PositiveIntegerField("reportes de fuga", default=0)
    no_water_reports = models.PositiveIntegerField("reportes sin agua", default=0)
    source = models.CharField(max_length=16, choices=Source.choices)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-reported_on",)
        constraints = (
            models.UniqueConstraint(
                fields=("zone", "reported_on"), name="unique_daily_zone_incidents"
            ),
        )
        indexes = (models.Index(fields=("zone", "-reported_on")),)
        verbose_name = "resumen diario de incidencias"
        verbose_name_plural = "resúmenes diarios de incidencias"

    def __str__(self):
        return f"{self.zone} · {self.reported_on}"
