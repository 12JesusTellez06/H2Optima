from django.db import models


class DemandForecast(models.Model):
    created_by = models.ForeignKey(
        "auth.User",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="demand_forecasts",
        verbose_name="creado por",
    )
    zone = models.ForeignKey(
        "geography.Zone", on_delete=models.PROTECT, related_name="demand_forecasts"
    )
    target_date = models.DateField("fecha pronosticada")
    predicted_demand_m3 = models.DecimalField(max_digits=12, decimal_places=2)
    lower_bound_m3 = models.DecimalField(max_digits=12, decimal_places=2)
    upper_bound_m3 = models.DecimalField(max_digits=12, decimal_places=2)
    demand_pressure = models.CharField(max_length=12)
    model_name = models.CharField(max_length=80, default="XGBoost")
    model_version = models.CharField(max_length=80)
    feature_snapshot = models.JSONField("variables utilizadas")
    provenance = models.JSONField("procedencia de variables")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-created_at",)
        indexes = (
            models.Index(fields=("zone", "-target_date")),
            models.Index(fields=("-created_at",)),
        )
        verbose_name = "pronóstico de demanda"
        verbose_name_plural = "pronósticos de demanda"

    def __str__(self):
        return f"{self.zone} · {self.target_date} · {self.predicted_demand_m3} m³"
