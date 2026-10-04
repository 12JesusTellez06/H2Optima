from django.contrib import admin

from .models import DailyIncidentAggregate


@admin.register(DailyIncidentAggregate)
class DailyIncidentAggregateAdmin(admin.ModelAdmin):
    list_display = ("reported_on", "zone", "leak_reports", "no_water_reports", "source")
    list_filter = ("source", "zone")
    date_hierarchy = "reported_on"
