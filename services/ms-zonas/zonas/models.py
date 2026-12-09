from django.core.validators import MaxValueValidator, MinValueValidator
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


class TelemetryReading(models.Model):
    class Source(models.TextChoices):
        SENSOR = "SENSOR", "Sensor"
        IMPORT = "IMPORT", "Importación"
        SIMULATED = "SIMULATED", "Simulada"

    zone = models.ForeignKey(
        "zonas.Zone", on_delete=models.PROTECT, related_name="telemetry_readings"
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


class DailyIncidentAggregate(models.Model):
    class Source(models.TextChoices):
        CITIZEN = "CITIZEN", "Reporte ciudadano"
        IMPORT = "IMPORT", "Importación"
        SIMULATED = "SIMULATED", "Simulada"

    zone = models.ForeignKey(
        "zonas.Zone", on_delete=models.PROTECT, related_name="incident_aggregates"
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
