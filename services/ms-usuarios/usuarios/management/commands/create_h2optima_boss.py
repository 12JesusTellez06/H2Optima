from getpass import getpass

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.core.validators import validate_email


class Command(BaseCommand):
    help = "Crea de forma interactiva una cuenta de jefe para H2Optima."

    def add_arguments(self, parser):
        parser.add_argument("--email", required=True, help="Correo institucional del jefe.")
        parser.add_argument("--first-name", default="", help="Nombre(s) del jefe.")
        parser.add_argument("--last-name", default="", help="Apellidos del jefe.")

    def handle(self, *args, **options):
        email = options["email"].strip().lower()
        try:
            validate_email(email)
        except ValidationError as error:
            raise CommandError("El correo indicado no es válido.") from error

        user_model = get_user_model()
        if user_model.objects.filter(username=email).exists():
            raise CommandError(f"Ya existe una cuenta con el correo {email}.")

        password = getpass("Contraseña del jefe: ")
        confirmation = getpass("Confirma la contraseña: ")
        if not password:
            raise CommandError("La contraseña no puede estar vacía.")
        if password != confirmation:
            raise CommandError("Las contraseñas no coinciden.")

        boss = user_model.objects.create_superuser(
            username=email,
            email=email,
            password=password,
            first_name=options["first_name"].strip(),
            last_name=options["last_name"].strip(),
        )
        boss_group, _ = Group.objects.get_or_create(name="Jefes H2Optima")
        boss.groups.add(boss_group)
        self.stdout.write(
            self.style.SUCCESS(
                f"Jefe creado: {email}. Ya puede ingresar desde el selector Jefe en http://localhost:8080/"
            )
        )
