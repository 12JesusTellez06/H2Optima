from django.contrib import admin
from django.contrib.auth import get_user_model
from django.contrib.auth.admin import UserAdmin

from .models import ActivityLog, OperatorProfile

User = get_user_model()
admin.site.unregister(User)


@admin.register(User)
class H2OptimaUserAdmin(UserAdmin):
    list_display = (
        "username",
        "email",
        "full_name",
        "account_role",
        "is_active",
        "last_login",
    )
    list_filter = ("is_staff", "is_active", "groups")
    search_fields = ("username", "email", "first_name", "last_name")

    @admin.display(description="Nombre")
    def full_name(self, obj):
        return obj.get_full_name() or "—"

    @admin.display(description="Rol", ordering="is_staff")
    def account_role(self, obj):
        return "Jefe" if obj.is_staff else "Trabajador"


@admin.register(OperatorProfile)
class OperatorProfileAdmin(admin.ModelAdmin):
    list_display = (
        "user",
        "zone",
        "paternal_surname",
        "maternal_surname",
        "created_by",
        "created_at",
    )
    list_filter = ("zone",)
    search_fields = ("user__username", "user__first_name", "user__last_name")


@admin.register(ActivityLog)
class ActivityLogAdmin(admin.ModelAdmin):
    list_display = ("created_at", "user", "action", "module", "successful")
    list_filter = ("action", "module", "successful")
    search_fields = ("user__username", "description")
    readonly_fields = ("created_at",)
