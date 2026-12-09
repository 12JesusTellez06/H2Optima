from django.db import models


class DemandForecast(models.Model):
    """Pronóstico guardado con folio.

    El usuario y la zona pertenecen a otros microservicios (ms-usuarios y
    ms-zonas), así que se guardan su identificador y una copia de sus datos
    en el momento del pronóstico.  Así el historial queda trazable aunque
    después cambie el nombre o la región del trabajador.
    """

    class Mode(models.TextChoices):
        AUTOMATIC = "automatico", "Automático"
        MANUAL = "manual", "Manual"

    created_by_id = models.PositiveBigIntegerField("id del usuario", null=True, blank=True)
    created_by_email = models.CharField(max_length=254, blank=True)
    created_by_name = models.CharField(max_length=200, blank=True)
    created_by_role = models.CharField(max_length=20, blank=True)
    zone_code = models.CharField("clave de zona", max_length=16)
    zone_name = models.CharField("nombre de zona", max_length=120)
    target_date = models.DateField("fecha pronosticada")
    predicted_demand_m3 = models.DecimalField(max_digits=12, decimal_places=2)
    lower_bound_m3 = models.DecimalField(max_digits=12, decimal_places=2)
    upper_bound_m3 = models.DecimalField(max_digits=12, decimal_places=2)
    demand_pressure = models.CharField(max_length=12)
    capture_mode = models.CharField(max_length=12, choices=Mode.choices, default=Mode.AUTOMATIC)
    model_name = models.CharField(max_length=80, default="XGBoost")
    model_version = models.CharField(max_length=80)
    feature_snapshot = models.JSONField("variables utilizadas")
    provenance = models.JSONField("procedencia de variables")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-created_at",)
        indexes = (
            models.Index(fields=("zone_code", "-target_date")),
            models.Index(fields=("created_by_id", "-created_at")),
            models.Index(fields=("-created_at",)),
        )
        verbose_name = "pronóstico de demanda"
        verbose_name_plural = "pronósticos de demanda"

    def __str__(self):
        return f"{self.zone_name} · {self.target_date} · {self.predicted_demand_m3} m³"
