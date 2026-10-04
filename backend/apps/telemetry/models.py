from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models


class TelemetryReading(models.Model):
    class Source(models.TextChoices):
        SENSOR = "SENSOR", "Sensor"
        IMPORT = "IMPORT", "Importación"
        SIMULATED = "SIMULATED", "Simulada"

    zone = models.ForeignKey(
        "geography.Zone", on_delete=models.PROTECT, related_name="telemetry_readings"
    )
    observed_on = models.DateField("fecha de lectura")
    consumption_m3 = models.DecimalField("consumo (m³)", max_digits=12, decimal_places=2)
    tank_level_pct = models.DecimalField(
        "nivel de tanque (%)",
        max_digits=5,
        decimal_places=2,
        validators=(MinValueValidator(0), MaxValueValidator(100)),
    )
    supply_hours = models.DecimalField(
        "horas de suministro",
        max_digits=4,
        decimal_places=2,
        validators=(MinValueValidator(0), MaxValueValidator(24)),
    )
    source = models.CharField(max_length=16, choices=Source.choices)
    quality_score = models.DecimalField(
        "calidad (%)",
        max_digits=5,
        decimal_places=2,
        default=100,
        validators=(MinValueValidator(0), MaxValueValidator(100)),
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-observed_on",)
        constraints = (
            models.UniqueConstraint(
                fields=("zone", "observed_on"), name="unique_daily_zone_telemetry"
            ),
        )
        indexes = (models.Index(fields=("zone", "-observed_on")),)
        verbose_name = "lectura diaria"
        verbose_name_plural = "lecturas diarias"

    def __str__(self):
        return f"{self.zone} · {self.observed_on}"
