from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand

from usuarios.credentials import generate_initial_password


class Command(BaseCommand):
    help = "Lista las cuentas institucionales y su estado sin revelar contraseñas guardadas."

    def add_arguments(self, parser):
        parser.add_argument(
            "--show-hash",
            action="store_true",
            help="Muestra el hash almacenado; nunca muestra la contraseña original.",
        )
        parser.add_argument(
            "--contrasena-inicial",
            action="store_true",
            help=(
                "Para trabajadores, muestra la contraseña que genera el sistema "
                "(ApellidoPaterno@) y comprueba si sigue siendo la vigente."
            ),
        )

    def handle(self, *args, **options):
        users = get_user_model().objects.select_related("operator_profile").order_by("id")
        if not users.exists():
            self.stdout.write(self.style.WARNING("No hay cuentas registradas."))
            return

        headers = ("ID", "ROL", "ESTADO", "CORREO", "NOMBRE", "REGION", "CONTRASEÑA")
        rows = []
        for user in users:
            role = "JEFE" if user.is_staff else "TRABAJADOR"
            status = "ACTIVO" if user.is_active else "BLOQUEADO"
            profile = getattr(user, "operator_profile", None)
            password = user.password if options["show_hash"] else "CIFRADA"
            if options["contrasena_inicial"]:
                password = self._initial_password(user, profile)
            rows.append(
                (
                    str(user.pk),
                    role,
                    status,
                    user.email or user.username,
                    user.get_full_name() or "—",
                    (profile.zone_name if profile and profile.zone_name else "—"),
                    password,
                )
            )

        widths = [
            max(len(headers[index]), *(len(row[index]) for row in rows))
            for index in range(len(headers))
        ]
        template = "  ".join(f"{{:<{width}}}" for width in widths)
        self.stdout.write(template.format(*headers))
        self.stdout.write(template.format(*("─" * width for width in widths)))
        for row in rows:
            self.stdout.write(template.format(*row))

    @staticmethod
    def _initial_password(user, profile):
        surname = profile.paternal_surname if profile else ""
        if not surname:
            return "(la que se escribió al crearla)"
        candidate = generate_initial_password(surname)
        if user.check_password(candidate):
            return candidate
        return "(fue cambiada; restablécela desde el panel del jefe)"
