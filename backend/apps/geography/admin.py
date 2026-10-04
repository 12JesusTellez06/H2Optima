from django.contrib import admin

from .models import Zone


@admin.register(Zone)
class ZoneAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "settlement_type", "postal_code", "is_active")
    list_filter = ("settlement_type", "is_active", "service_priority")
    search_fields = ("code", "name")
