from io import StringIO
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.management import call_command
from django.test import TestCase


class AccountManagementCommandTests(TestCase):
    @patch(
        "apps.accounts.management.commands.create_h2optima_boss.getpass",
        side_effect=["Segura@2026", "Segura@2026"],
    )
    def test_create_boss_creates_authorized_account(self, _getpass):
        call_command(
            "create_h2optima_boss",
            email="jefe@jiquilpan.gob.mx",
            first_name="María",
            last_name="García",
            stdout=StringIO(),
        )

        boss = get_user_model().objects.get(username="jefe@jiquilpan.gob.mx")
        self.assertTrue(boss.is_staff)
        self.assertTrue(boss.is_superuser)
        self.assertTrue(boss.check_password("Segura@2026"))
        self.assertTrue(
            Group.objects.get(name="Jefes H2Optima").user_set.filter(pk=boss.pk).exists()
        )

    def test_list_users_hides_password_hash_by_default(self):
        get_user_model().objects.create_user(
            username="trabajador@jiquilpan.gob.mx",
            email="trabajador@jiquilpan.gob.mx",
            password="Temporal@",
        )
        output = StringIO()

        call_command("list_h2optima_users", stdout=output)

        result = output.getvalue()
        self.assertIn("trabajador@jiquilpan.gob.mx", result)
        self.assertIn("CIFRADA", result)
        self.assertNotIn("Temporal@", result)
