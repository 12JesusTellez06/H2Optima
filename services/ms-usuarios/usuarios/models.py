from django.conf import settings
from django.db import models


class OperatorProfile(models.Model):
    """Datos adicionales del trabajador.

    La región se guarda por su clave (``zone_code``) porque las zonas
    pertenecen al microservicio ms-zonas: aquí solo se conserva la referencia
    y una copia del nombre para mostrarlo sin consultar otro servicio.
    """

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="operator_profile",
    )
    paternal_surname = models.CharField("apellido paterno", max_length=80)
    maternal_surname = models.CharField("apellido materno", max_length=80, blank=True)
    zone_code = models.CharField("clave de región", max_length=16, blank=True)
    zone_name = models.CharField("nombre de región", max_length=120, blank=True)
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


class WhatsAppContact(models.Model):
    """Número de WhatsApp de cualquier usuario (jefe o trabajador).

    Se guarda en formato internacional sin signos, por ejemplo 523531234567.
    ms-notificaciones lo consulta para enviar los mensajes.
    """

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="whatsapp_contact",
    )
    number = models.CharField("número de WhatsApp", max_length=20)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "contacto de WhatsApp"
        verbose_name_plural = "contactos de WhatsApp"

    def __str__(self):
        return f"{self.user} · {self.number}"


class ActivityLog(models.Model):
    """Bitácora central: cualquier microservicio registra aquí lo que hace un usuario."""

    class Action(models.TextChoices):
        LOGIN = "LOGIN", "Inicio de sesión"
        LOGOUT = "LOGOUT", "Cierre de sesión"
        VIEW = "VIEW", "Consulta de módulo"
        FORECAST = "FORECAST", "Pronóstico generado"
        USER_CREATED = "USER_CREATED", "Trabajador creado"
        PASSWORD_RESET = "PASSWORD_RESET", "Contraseña restablecida"
        STATUS_CHANGED = "STATUS_CHANGED", "Estado de cuenta modificado"
        PROFILE_UPDATED = "PROFILE_UPDATED", "Perfil actualizado"
        MESSAGE = "MESSAGE", "Mensaje de WhatsApp"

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
    source_service = models.CharField("servicio de origen", max_length=40, default="ms-usuarios")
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
