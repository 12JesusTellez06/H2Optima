import re

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import TestCase
from django.urls import reverse

from apps.accounts.forms import InstitutionalRegistrationForm
from apps.accounts.models import ActivityLog, OperatorProfile
from apps.accounts.services import (
    build_email_base,
    generate_initial_password,
    generate_unique_email,
)
from apps.forecasting.models import DemandForecast
from apps.geography.models import Zone


class CredentialGenerationTests(TestCase):
    def test_builds_alias_from_significant_names_and_ignores_connectors(self):
        base = build_email_base("José de Jesús", "Téllez", "Olloqui")

        self.assertEqual(base, "jojeteol")

    def test_generates_two_random_digits_and_the_institutional_domain(self):
        email = generate_unique_email("José de Jesús", "Téllez", "Olloqui")
        local_part, domain = email.split("@")

        self.assertEqual(domain, "jiquilpan.gob.mx")
        self.assertEqual(re.sub(r"\d", "", local_part), "jojeteol")
        self.assertEqual(len(re.findall(r"\d", local_part)), 2)

    def test_builds_initial_password_from_paternal_surname(self):
        self.assertEqual(generate_initial_password("Téllez"), "Tellez@")


class InstitutionalRegistrationTests(TestCase):
    def test_creates_operator_with_hashed_password_and_group(self):
        zone = Zone.objects.create(code="JIQ-CEN", name="Centro", settlement_type="Colonia")
        form = InstitutionalRegistrationForm(
            {
                "given_names": "José de Jesús",
                "paternal_surname": "Téllez",
                "maternal_surname": "Olloqui",
                "zone": zone.pk,
            }
        )

        self.assertTrue(form.is_valid(), form.errors)
        user, credentials = form.save()

        self.assertEqual(user.email, credentials["email"])
        self.assertTrue(user.check_password("Tellez@"))
        self.assertNotEqual(user.password, "Tellez@")
        operator_group = Group.objects.get(name="Operadores H2Optima")
        self.assertTrue(operator_group.user_set.filter(pk=user.pk).exists())
        self.assertEqual(OperatorProfile.objects.get(user=user).zone, zone)

    def test_rejects_numbers_in_person_names(self):
        zone = Zone.objects.create(code="JIQ-CEN", name="Centro", settlement_type="Colonia")
        form = InstitutionalRegistrationForm(
            {
                "given_names": "José 12",
                "paternal_surname": "Téllez",
                "maternal_surname": "Olloqui",
                "zone": zone.pk,
            }
        )

        self.assertFalse(form.is_valid())
        self.assertIn("given_names", form.errors)


class AccessViewTests(TestCase):
    def test_anonymous_boss_page_redirects_to_institutional_access(self):
        response = self.client.get(reverse("accounts:boss_dashboard"))

        self.assertRedirects(
            response,
            f"{reverse('accounts:access')}?next={reverse('accounts:boss_dashboard')}",
        )

    def test_boss_can_create_worker_and_credentials_are_displayed_once(self):
        boss = get_user_model().objects.create_user(
            username="jefe@jiquilpan.gob.mx",
            password="Jefatura@",
            is_staff=True,
        )
        zone = Zone.objects.create(code="JIQ-CEN", name="Centro", settlement_type="Colonia")
        self.client.force_login(boss)
        response = self.client.post(
            reverse("accounts:boss_worker_create"),
            {
                "action": "create_worker",
                "given_names": "José de Jesús",
                "paternal_surname": "Téllez",
                "maternal_surname": "Olloqui",
                "zone": zone.pk,
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Credenciales generadas")
        self.assertContains(response, "@jiquilpan.gob.mx")
        self.assertContains(response, "Tellez@")

    def test_boss_has_separate_worker_and_forecast_pages(self):
        boss = get_user_model().objects.create_user(
            username="jefe@jiquilpan.gob.mx", password="Jefatura@", is_staff=True
        )
        zone = Zone.objects.create(code="JIQ-CEN", name="Centro", settlement_type="Colonia")
        worker = get_user_model().objects.create_user(
            username="operador@jiquilpan.gob.mx",
            email="operador@jiquilpan.gob.mx",
            password="Temporal@",
            first_name="Carlos",
            last_name="Téllez Olloqui",
        )
        OperatorProfile.objects.create(
            user=worker,
            paternal_surname="Téllez",
            maternal_surname="Olloqui",
            zone=zone,
            created_by=boss,
        )
        DemandForecast.objects.create(
            created_by=worker,
            zone=zone,
            target_date="2026-10-09",
            predicted_demand_m3=1400,
            lower_bound_m3=1300,
            upper_bound_m3=1500,
            demand_pressure="media",
            model_version="test",
            feature_snapshot={},
            provenance={},
        )
        self.client.force_login(boss)

        workers = self.client.get(reverse("accounts:boss_workers"))
        individual = self.client.get(
            reverse("accounts:boss_worker_forecasts", args=[worker.pk])
        )
        today = self.client.get(reverse("accounts:boss_forecasts_today"))

        self.assertContains(workers, "Ver y editar")
        self.assertContains(workers, "Centro")
        self.assertContains(individual, "Pronósticos individuales")
        self.assertContains(individual, "1400")
        self.assertContains(today, "Todos los pronósticos generados hoy")

    def test_operator_can_log_in_with_generated_credentials(self):
        user = get_user_model().objects.create_user(
            username="joj1eteol2@jiquilpan.gob.mx",
            email="joj1eteol2@jiquilpan.gob.mx",
            password="Tellez@",
        )

        response = self.client.post(
            reverse("accounts:access"),
            {
                "action": "worker_login",
                "worker-username": user.username,
                "worker-password": "Tellez@",
            },
        )

        self.assertRedirects(response, reverse("dashboard:forecast"))
        self.assertEqual(int(self.client.session["_auth_user_id"]), user.pk)
        self.assertTrue(
            ActivityLog.objects.filter(user=user, action=ActivityLog.Action.LOGIN).exists()
        )

    def test_worker_cannot_use_boss_login_or_open_boss_dashboard(self):
        worker = get_user_model().objects.create_user(
            username="trabajador@jiquilpan.gob.mx",
            password="Temporal@",
        )

        response = self.client.post(
            reverse("accounts:access"),
            {
                "action": "boss_login",
                "boss-username": worker.username,
                "boss-password": "Temporal@",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "cuenta pertenece a un trabajador")
        self.client.force_login(worker)
        self.assertEqual(
            self.client.get(reverse("accounts:boss_dashboard")).status_code,
            403,
        )

    def test_boss_login_redirects_to_supervision_panel(self):
        boss = get_user_model().objects.create_user(
            username="jefe@jiquilpan.gob.mx",
            password="Jefatura@",
            is_staff=True,
        )

        response = self.client.post(
            reverse("accounts:access"),
            {
                "action": "boss_login",
                "boss-username": boss.username,
                "boss-password": "Jefatura@",
            },
        )

        self.assertRedirects(response, reverse("accounts:boss_dashboard"))
