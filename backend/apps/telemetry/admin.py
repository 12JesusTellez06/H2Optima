from django.contrib import admin

from .models import TelemetryReading


@admin.register(TelemetryReading)
class TelemetryReadingAdmin(admin.ModelAdmin):
    list_display = ("observed_on", "zone", "consumption_m3", "tank_level_pct", "source")
    list_filter = ("source", "zone")
    date_hierarchy = "observed_on"
