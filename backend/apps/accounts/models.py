from django.conf import settings
from django.db import models


class OperatorProfile(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="operator_profile",
    )
    paternal_surname = models.CharField("apellido paterno", max_length=80)
    maternal_surname = models.CharField("apellido materno", max_length=80, blank=True)
    zone = models.ForeignKey(
        "geography.Zone",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="assigned_operators",
        verbose_name="región asignada",
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="created_operators",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "perfil de trabajador"
        verbose_name_plural = "perfiles de trabajadores"

    def __str__(self):
        return self.user.get_full_name() or self.user.username


class ActivityLog(models.Model):
    class Action(models.TextChoices):
        LOGIN = "LOGIN", "Inicio de sesión"
        LOGOUT = "LOGOUT", "Cierre de sesión"
        VIEW = "VIEW", "Consulta de módulo"
        FORECAST = "FORECAST", "Pronóstico generado"
        USER_CREATED = "USER_CREATED", "Trabajador creado"
        PASSWORD_RESET = "PASSWORD_RESET", "Contraseña restablecida"
        STATUS_CHANGED = "STATUS_CHANGED", "Estado de cuenta modificado"
        PROFILE_UPDATED = "PROFILE_UPDATED", "Perfil actualizado"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="h2optima_activity",
    )
    action = models.CharField(max_length=32, choices=Action.choices)
    module = models.CharField(max_length=60)
    description = models.CharField(max_length=255)
    successful = models.BooleanField(default=True)
    metadata = models.JSONField(default=dict, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-created_at",)
        indexes = (
            models.Index(fields=("user", "-created_at")),
            models.Index(fields=("action", "-created_at")),
        )
        verbose_name = "actividad de usuario"
        verbose_name_plural = "actividades de usuarios"

    def __str__(self):
        return f"{self.get_action_display()} · {self.user or 'Anónimo'}"
