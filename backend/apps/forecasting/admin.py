from django.contrib import admin

from .models import DemandForecast


@admin.register(DemandForecast)
class DemandForecastAdmin(admin.ModelAdmin):
    list_display = (
        "target_date",
        "zone",
        "created_by",
        "predicted_demand_m3",
        "demand_pressure",
        "created_at",
    )
    list_filter = ("demand_pressure", "zone")
    date_hierarchy = "target_date"
    readonly_fields = ("feature_snapshot", "provenance", "created_at")
