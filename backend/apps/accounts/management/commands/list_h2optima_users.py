from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = "Lista las cuentas institucionales y su estado sin revelar contraseñas."

    def add_arguments(self, parser):
        parser.add_argument(
            "--show-hash",
            action="store_true",
            help="Muestra el hash almacenado; nunca muestra la contraseña original.",
        )

    def handle(self, *args, **options):
        users = get_user_model().objects.order_by("id")
        if not users.exists():
            self.stdout.write(self.style.WARNING("No hay cuentas registradas."))
            return

        headers = ("ID", "ROL", "ESTADO", "CORREO", "NOMBRE", "CONTRASEÑA")
        rows = []
        for user in users:
            role = "JEFE" if user.is_staff else "TRABAJADOR"
            status = "ACTIVO" if user.is_active else "BLOQUEADO"
            password = user.password if options["show_hash"] else "CIFRADA"
            rows.append(
                (
                    str(user.pk),
                    role,
                    status,
                    user.email or user.username,
                    user.get_full_name() or "—",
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
