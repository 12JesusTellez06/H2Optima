"""Cuentas de demostración para la versión publicada en internet.

Crea (si no existen) un jefe y un operador con la contraseña de la variable
de entorno DEMO_PASSWORD. Los números de WhatsApp son ficticios: en la
versión publicada los mensajes se guardan en modo simulado.
"""

import os
import secrets

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.management.base import BaseCommand
from django.db import transaction

from usuarios.models import OperatorProfile, WhatsAppContact

BOSS = {
    "email": "jefe@jiquilpan.gob.mx",
    "first_name": "Jefatura",
    "last_name": "H2Optima",
    "whatsapp": "523530000000",
}
WORKER = {
    "email": "operador@jiquilpan.gob.mx",
    "first_name": "Operador",
    "paternal": "Demo",
    "maternal": "Jiquilpan",
    "zone_code": "JIQ-ARB",
    "zone_name": "Arboledas",
    "whatsapp": "523530000001",
}


class Command(BaseCommand):
    help = "Crea las cuentas de demostración (jefe y operador) si no existen."

    def handle(self, *args, **options):
        password = os.environ.get("DEMO_PASSWORD", "").strip()
        generated = not password
        if generated:
            password = secrets.token_urlsafe(9)

        users = get_user_model()
        with transaction.atomic():
            boss = users.objects.filter(username=BOSS["email"]).first()
            if boss is None:
                boss = users.objects.create_superuser(
                    username=BOSS["email"],
                    email=BOSS["email"],
                    password=password,
                    first_name=BOSS["first_name"],
                    last_name=BOSS["last_name"],
                )
                boss.groups.add(Group.objects.get_or_create(name="Jefes H2Optima")[0])
            else:
                boss.set_password(password)
                boss.save(update_fields=("password",))
            WhatsAppContact.objects.update_or_create(
                user=boss, defaults={"number": BOSS["whatsapp"]}
            )

            worker = users.objects.filter(username=WORKER["email"]).first()
            if worker is None:
                worker = users.objects.create_user(
                    username=WORKER["email"],
                    email=WORKER["email"],
                    password=password,
                    first_name=WORKER["first_name"],
                    last_name=f"{WORKER['paternal']} {WORKER['maternal']}",
                )
                worker.groups.add(Group.objects.get_or_create(name="Operadores H2Optima")[0])
                OperatorProfile.objects.create(
                    user=worker,
                    paternal_surname=WORKER["paternal"],
                    maternal_surname=WORKER["maternal"],
                    zone_code=WORKER["zone_code"],
                    zone_name=WORKER["zone_name"],
                    created_by=boss,
                )
            else:
                worker.set_password(password)
                worker.save(update_fields=("password",))
            WhatsAppContact.objects.update_or_create(
                user=worker, defaults={"number": WORKER["whatsapp"]}
            )

        self.stdout.write(f"Cuentas de demostración listas: {BOSS['email']} y {WORKER['email']}.")
        if generated:
            self.stdout.write(
                "DEMO_PASSWORD no estaba definida; contraseña generada para esta sesión: "
                f"{password}"
            )
