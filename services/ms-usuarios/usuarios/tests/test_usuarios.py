import re
from io import StringIO
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APITestCase

from usuarios.credentials import (
    build_email_base,
    generate_initial_password,
    generate_unique_email,
)
from usuarios.models import ActivityLog, OperatorProfile
from usuarios.security import decode_token, issue_token

CENTRO = {"codigo": "JIQ-CEN", "nombre": "Centro"}


class CredentialGenerationTests(APITestCase):
    def test_builds_alias_from_significant_names_and_ignores_connectors(self):
        self.assertEqual(build_email_base("José de Jesús", "Téllez", "Olloqui"), "jojeteol")

    def test_generates_two_random_digits_and_the_institutional_domain(self):
        local_part, domain = generate_unique_email("José de Jesús", "Téllez", "Olloqui").split("@")
        self.assertEqual(domain, "jiquilpan.gob.mx")
        self.assertEqual(re.sub(r"\d", "", local_part), "jojeteol")
        self.assertEqual(len(re.findall(r"\d", local_part)), 2)

    def test_builds_initial_password_from_paternal_surname(self):
        self.assertEqual(generate_initial_password("Téllez"), "Tellez@")


class BaseUsersTest(APITestCase):
    def setUp(self):
        users = get_user_model()
        self.boss = users.objects.create_user(
            username="jefe@jiquilpan.gob.mx",
            email="jefe@jiquilpan.gob.mx",
            password="Jefatura@",
            first_name="Jose de Jesus",
            last_name="Tellez Olloqui",
            is_staff=True,
        )
        self.worker = users.objects.create_user(
            username="ca1rte2@jiquilpan.gob.mx",
            email="ca1rte2@jiquilpan.gob.mx",
            password="Tellez@",
            first_name="Carlos",
            last_name="Téllez Ruiz",
        )
        OperatorProfile.objects.create(
            user=self.worker,
            paternal_surname="Téllez",
            maternal_surname="Ruiz",
            zone_code="JIQ-CEN",
            zone_name="Centro",
            created_by=self.boss,
        )

    def authenticate(self, user):
        token, _ = issue_token(user)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
        return token


class LoginTests(BaseUsersTest):
    def test_worker_login_returns_token_with_role_and_zone(self):
        response = self.client.post(
            "/api/usuarios/auth/login/",
            {"email": "CA1RTE2@jiquilpan.gob.mx", "password": "Tellez@", "rol": "trabajador"},
            format="json",
        )
        self.assertEqual(response.status_code, 200, response.content)
        claims = decode_token(response.data["token"])
        self.assertEqual(claims["role"], "trabajador")
        self.assertEqual(claims["zone"], "JIQ-CEN")
        self.assertEqual(response.data["destino"], "pronostico")
        self.assertTrue(
            ActivityLog.objects.filter(user=self.worker, action="LOGIN", successful=True).exists()
        )

    def test_worker_cannot_use_boss_access(self):
        response = self.client.post(
            "/api/usuarios/auth/login/",
            {"email": "ca1rte2@jiquilpan.gob.mx", "password": "Tellez@", "rol": "jefe"},
            format="json",
        )
        self.assertEqual(response.status_code, 403)
        self.assertTrue(ActivityLog.objects.filter(user=self.worker, successful=False).exists())

    def test_wrong_password_is_rejected(self):
        response = self.client.post(
            "/api/usuarios/auth/login/",
            {"email": "jefe@jiquilpan.gob.mx", "password": "otra", "rol": "jefe"},
            format="json",
        )
        self.assertEqual(response.status_code, 401)

    def test_refresh_returns_token_with_current_zone(self):
        self.authenticate(self.worker)
        profile = self.worker.operator_profile
        profile.zone_code, profile.zone_name = "JIQ-PAL", "Las Palmas"
        profile.save()
        response = self.client.post("/api/usuarios/auth/renovar/")
        self.assertEqual(decode_token(response.data["token"])["zone"], "JIQ-PAL")

    def test_blocked_account_loses_access_immediately(self):
        self.authenticate(self.worker)
        self.worker.is_active = False
        self.worker.save()
        self.assertEqual(self.client.get("/api/usuarios/auth/me/").status_code, 401)


class BossTests(BaseUsersTest):
    def test_worker_cannot_list_workers(self):
        self.authenticate(self.worker)
        self.assertEqual(self.client.get("/api/usuarios/trabajadores/").status_code, 403)

    @patch("usuarios.views.fetch_zone", return_value=CENTRO)
    def test_boss_creates_worker_with_generated_credentials(self, fetch_zone):
        self.authenticate(self.boss)
        response = self.client.post(
            "/api/usuarios/trabajadores/",
            {
                "nombres": "José de Jesús",
                "apellido_paterno": "Téllez",
                "apellido_materno": "Olloqui",
                "zona": "JIQ-CEN",
            },
            format="json",
        )
        self.assertEqual(response.status_code, 201, response.content)
        credentials = response.data["credenciales"]
        self.assertTrue(credentials["email"].endswith("@jiquilpan.gob.mx"))
        self.assertEqual(credentials["password"], "Tellez@")
        user = get_user_model().objects.get(email=credentials["email"])
        self.assertTrue(user.check_password("Tellez@"))
        self.assertEqual(user.operator_profile.zone_name, "Centro")
        self.assertEqual(response.data["trabajador"]["zona"]["codigo"], "JIQ-CEN")

    @patch("usuarios.views.fetch_zone", return_value=None)
    def test_unknown_zone_is_rejected(self, fetch_zone):
        self.authenticate(self.boss)
        response = self.client.post(
            "/api/usuarios/trabajadores/",
            {"nombres": "Ana", "apellido_paterno": "Ruiz", "apellido_materno": "Paz", "zona": "X"},
            format="json",
        )
        self.assertEqual(response.status_code, 400)

    def test_rejects_numbers_in_names(self):
        self.authenticate(self.boss)
        response = self.client.post(
            "/api/usuarios/trabajadores/",
            {
                "nombres": "José 12",
                "apellido_paterno": "Téllez",
                "apellido_materno": "O",
                "zona": "A",
            },
            format="json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("nombres", response.data)

    @patch("usuarios.views.fetch_zone", return_value={"codigo": "JIQ-PAL", "nombre": "Las Palmas"})
    def test_boss_edits_blocks_and_resets_password(self, fetch_zone):
        self.authenticate(self.boss)
        url = f"/api/usuarios/trabajadores/{self.worker.pk}/"
        edited = self.client.patch(
            url,
            {"nombres": "Carlos", "apellido_paterno": "Téllez", "zona": "JIQ-PAL"},
            format="json",
        )
        self.assertEqual(edited.data["zona"]["nombre"], "Las Palmas")
        blocked = self.client.post(f"{url}estado/", {}, format="json")
        self.assertFalse(blocked.data["activo"])
        reset = self.client.post(f"{url}contrasena/", {}, format="json")
        self.assertEqual(reset.data["password"], "Tellez@")
        actions = set(ActivityLog.objects.values_list("action", flat=True))
        self.assertTrue({"PROFILE_UPDATED", "STATUS_CHANGED", "PASSWORD_RESET"} <= actions)

    def test_other_services_can_record_activity_and_boss_reads_it(self):
        self.authenticate(self.worker)
        created = self.client.post(
            "/api/usuarios/actividad/",
            {
                "accion": "FORECAST",
                "modulo": "Pronóstico",
                "descripcion": "Generó el pronóstico #7.",
                "servicio": "ms-pronosticos",
            },
            format="json",
            HTTP_X_FORWARDED_FOR="10.0.0.5",
        )
        self.assertEqual(created.status_code, 201)
        self.assertEqual(created.data["ip"], "10.0.0.5")
        self.authenticate(self.boss)
        listing = self.client.get(f"/api/usuarios/actividad/?usuario={self.worker.pk}")
        self.assertEqual(listing.data[0]["servicio"], "ms-pronosticos")
        summary = self.client.get("/api/usuarios/resumen/")
        self.assertEqual(summary.data["trabajadores"], 1)
        workers = self.client.get("/api/usuarios/trabajadores/?buscar=centro")
        self.assertEqual(workers.data[0]["actividad_total"], 1)


class WhatsAppContactTests(BaseUsersTest):
    def test_normalizes_mexican_numbers(self):
        from usuarios.credentials import normalize_whatsapp

        self.assertEqual(normalize_whatsapp("353 123 4567"), "523531234567")
        self.assertEqual(normalize_whatsapp("+52 1 353 123 4567"), "5213531234567")
        self.assertEqual(normalize_whatsapp(""), "")
        with self.assertRaises(ValueError):
            normalize_whatsapp("12345")

    @patch("usuarios.views.fetch_zone", return_value=CENTRO)
    def test_boss_saves_worker_whatsapp(self, fetch_zone):
        self.authenticate(self.boss)
        url = f"/api/usuarios/trabajadores/{self.worker.pk}/"
        response = self.client.patch(
            url,
            {
                "nombres": "Carlos",
                "apellido_paterno": "Téllez",
                "zona": "JIQ-CEN",
                "whatsapp": "3531234567",
            },
            format="json",
        )
        self.assertEqual(response.data["whatsapp"], "523531234567")
        bad = self.client.patch(
            url,
            {
                "nombres": "Carlos",
                "apellido_paterno": "Téllez",
                "zona": "JIQ-CEN",
                "whatsapp": "123",
            },
            format="json",
        )
        self.assertEqual(bad.status_code, 400)

    def test_worker_finds_his_boss_only_after_boss_registers_whatsapp(self):
        self.authenticate(self.worker)
        self.assertEqual(self.client.get("/api/usuarios/contactos/mi-jefe/").status_code, 404)
        self.authenticate(self.boss)
        me = self.client.patch(
            "/api/usuarios/auth/me/", {"whatsapp": "353 999 8877"}, format="json"
        )
        self.assertEqual(me.data["whatsapp"], "523539998877")
        self.authenticate(self.worker)
        boss = self.client.get("/api/usuarios/contactos/mi-jefe/")
        self.assertEqual(boss.data["whatsapp"], "523539998877")
        self.assertEqual(boss.data["id"], self.boss.pk)


class ListUsersCommandTests(BaseUsersTest):
    def test_shows_initial_password_only_when_it_is_still_valid(self):
        from io import StringIO

        from django.core.management import call_command

        output = StringIO()
        call_command("list_h2optima_users", "--contrasena-inicial", stdout=output)
        text = output.getvalue()
        self.assertIn("Tellez@", text)
        self.assertIn("(la que se escribió al crearla)", text)
        self.worker.set_password("Otra@")
        self.worker.save()
        output = StringIO()
        call_command("list_h2optima_users", "--contrasena-inicial", stdout=output)
        self.assertIn("fue cambiada", output.getvalue())


class WorkerWhatsAppEndpointTests(BaseUsersTest):
    def test_boss_sets_only_the_whatsapp_number(self):
        self.authenticate(self.boss)
        url = f"/api/usuarios/trabajadores/{self.worker.pk}/whatsapp/"
        response = self.client.patch(url, {"whatsapp": "3531112233"}, format="json")
        self.assertEqual(response.data["whatsapp"], "523531112233")
        self.assertEqual(response.data["zona"]["codigo"], "JIQ-CEN")
        self.assertEqual(self.client.patch(url, {"whatsapp": "12"}, format="json").status_code, 400)
        self.authenticate(self.worker)
        self.assertEqual(
            self.client.patch(url, {"whatsapp": "3531112233"}, format="json").status_code, 403
        )


class DemoAccountsCommandTests(TestCase):
    """Cuentas de la versión publicada en Render (seed_demo_accounts)."""

    def test_creates_boss_and_worker_once_with_demo_password(self):
        from django.core.management import call_command

        with patch.dict("os.environ", {"DEMO_PASSWORD": "Demo@2026"}):
            call_command("seed_demo_accounts", stdout=StringIO())
            call_command("seed_demo_accounts", stdout=StringIO())
        users = get_user_model().objects
        boss = users.get(username="jefe@jiquilpan.gob.mx")
        worker = users.get(username="operador@jiquilpan.gob.mx")
        self.assertTrue(boss.is_staff)
        self.assertTrue(boss.check_password("Demo@2026"))
        self.assertTrue(worker.check_password("Demo@2026"))
        self.assertEqual(worker.operator_profile.zone_code, "JIQ-ARB")
        self.assertEqual(boss.whatsapp_contact.number, "523530000000")
        self.assertEqual(users.count(), 2)
