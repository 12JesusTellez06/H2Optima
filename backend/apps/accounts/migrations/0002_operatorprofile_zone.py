import django.db.models.deletion
from django.db import migrations, models


def assign_existing_profiles(apps, schema_editor):
    operator_profile = apps.get_model("accounts", "OperatorProfile")
    zone = apps.get_model("geography", "Zone").objects.order_by("name").first()
    if zone:
        operator_profile.objects.filter(zone__isnull=True).update(zone=zone)


class Migration(migrations.Migration):
    dependencies = [
        ("accounts", "0001_initial"),
        ("geography", "0001_initial"),
    ]

    operations = [
        migrations.AddField(
            model_name="operatorprofile",
            name="zone",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.PROTECT,
                related_name="assigned_operators",
                to="geography.zone",
                verbose_name="región asignada",
            ),
        ),
        migrations.RunPython(assign_existing_profiles, migrations.RunPython.noop),
        migrations.AlterField(
            model_name="activitylog",
            name="action",
            field=models.CharField(
                choices=[
                    ("LOGIN", "Inicio de sesión"),
                    ("LOGOUT", "Cierre de sesión"),
                    ("VIEW", "Consulta de módulo"),
                    ("FORECAST", "Pronóstico generado"),
                    ("USER_CREATED", "Trabajador creado"),
                    ("PASSWORD_RESET", "Contraseña restablecida"),
                    ("STATUS_CHANGED", "Estado de cuenta modificado"),
                    ("PROFILE_UPDATED", "Perfil actualizado"),
                ],
                max_length=32,
            ),
        ),
    ]
