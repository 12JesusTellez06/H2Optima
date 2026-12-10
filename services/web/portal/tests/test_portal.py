"""El portal se prueba simulando las respuestas HTTP de los microservicios."""

import json
from datetime import date, timedelta
from unittest.mock import patch

import requests
from django.test import SimpleTestCase, override_settings

TOMORROW = (date.today() + timedelta(days=1)).isoformat()
WORKER = {
    "id": 7,
    "email": "ca1rte2@jiquilpan.gob.mx",
    "nombres": "Carlos",
    "apellidos": "Téllez Ruiz",
    "nombre_completo": "Carlos Téllez Ruiz",
    "apellido_paterno": "Téllez",
    "apellido_materno": "Ruiz",
    "rol": "trabajador",
    "activo": True,
    "zona": {"codigo": "JIQ-CEN", "nombre": "Centro"},
    "ultimo_acceso": None,
    "actividad_total": 3,
    "ultima_actividad": "2026-12-08T10:15:00-06:00",
}
BOSS = {
    **WORKER,
    "id": 1,
    "nombres": "José",
    "nombre_completo": "José Téllez",
    "rol": "jefe",
    "zona": None,
}
ZONES = [
    {"codigo": "JIQ-CEN", "nombre": "Centro", "tipo": "Colonia"},
    {"codigo": "JIQ-PAL", "nombre": "Las Palmas", "tipo": "Colonia"},
]
FORECAST = {
    "id": 31,
    "creado_por": {
        "id": 7,
        "nombre_completo": "Carlos Téllez Ruiz",
        "email": "x",
        "rol": "trabajador",
    },
    "zona": {"codigo": "JIQ-CEN", "nombre": "Centro"},
    "fecha_objetivo": TOMORROW,
    "demanda_m3": 1400.0,
    "inferior_m3": 1320.0,
    "superior_m3": 1480.0,
    "presion": "media",
    "creado": "2026-12-08T09:00:00-06:00",
}


MESSAGE = {
    "id": 3,
    "tipo": "reporte_diario",
    "tipo_display": "Reporte de hoy (trabajador → jefe)",
    "remitente": {"id": 7, "nombre_completo": "Carlos Téllez Ruiz"},
    "destinatario": {"id": 1, "nombre_completo": "José Téllez", "whatsapp": "52353"},
    "texto": "💧 *H2Optima · Reporte de hoy*",
    "estado": "simulado",
    "estado_display": "Simulado",
    "error": "",
    "creado": "2026-12-08T18:00:00-06:00",
}


class FakeResponse:
    def __init__(self, status_code, data):
        self.status_code = status_code
        self._data = data
        self.text = json.dumps(data)
        self.content = data.encode() if isinstance(data, str) else self.text.encode()

    def json(self):
        return self._data


class FakeServices:
    """Responde como lo harían ms-usuarios, ms-zonas y ms-pronosticos."""

    def __init__(self, user=WORKER, down=()):
        self.user = user
        self.down = set(down)
        self.calls = []

    def __call__(self, method, url, headers=None, timeout=None, params=None, json=None):
        self.calls.append((method, url, json))
        service = url.split("//")[1].split(":")[0]
        if service in self.down:
            raise requests.ConnectionError("caído")
        path = url.split(":8000")[1]
        routes = {
            ("POST", "/api/usuarios/auth/login/"): lambda: self.login(json),
            ("GET", "/api/usuarios/auth/me/"): (200, self.user),
            ("POST", "/api/usuarios/auth/logout/"): (200, {}),
            ("POST", "/api/usuarios/auth/renovar/"): (
                200,
                {"token": "jwt-renovado", "usuario": self.user},
            ),
            ("POST", "/api/usuarios/actividad/"): (201, {}),
            ("GET", "/api/usuarios/resumen/"): (
                200,
                {"trabajadores": 1, "activos": 1, "actividad_hoy": 4},
            ),
            ("GET", "/api/usuarios/trabajadores/"): (200, [dict(WORKER)]),
            ("GET", "/api/usuarios/trabajadores/7/"): (200, dict(WORKER)),
            ("POST", "/api/usuarios/trabajadores/"): (
                201,
                {
                    "trabajador": WORKER,
                    "credenciales": {"email": "jo4jete1ol@jiquilpan.gob.mx", "password": "Tellez@"},
                },
            ),
            ("POST", "/api/usuarios/trabajadores/7/contrasena/"): (
                200,
                {"email": WORKER["email"], "password": "Tellez@"},
            ),
            ("GET", "/api/usuarios/actividad/"): (
                200,
                [
                    {
                        "usuario": {"nombre_completo": "Carlos"},
                        "accion_display": "Pronóstico generado",
                        "modulo": "Pronóstico",
                        "descripcion": "Generó el pronóstico #31",
                        "exitoso": True,
                        "ip": "10.0.0.1",
                        "fecha": "2026-12-08T09:00:00-06:00",
                    }
                ],
            ),
            ("GET", "/api/zonas/zonas/"): (200, ZONES),
            ("GET", "/api/zonas/calendario/"): (
                200,
                {"fecha_minima": "2026-11-15", "fecha_maxima": "2026-12-23"},
            ),
            ("GET", "/api/zonas/historial/"): (
                200,
                {
                    "zonas_activas": 10,
                    "fecha_minima": "2026-11-15",
                    "dias": [
                        {
                            "fecha": "2026-12-08",
                            "zonas": 10,
                            "consumo_total": 11000.5,
                            "nivel_promedio": 64.2,
                            "analizable": True,
                        },
                        {
                            "fecha": "2026-11-08",
                            "zonas": 10,
                            "consumo_total": 10800.0,
                            "nivel_promedio": 63.0,
                            "analizable": False,
                        },
                    ],
                },
            ),
            ("GET", "/api/pronosticos/resumen/"): (
                200,
                {"hoy": 2, "total": 5, "por_usuario": {"7": 5}},
            ),
            ("GET", "/api/pronosticos/registros/"): (200, [FORECAST]),
            ("GET", "/api/pronosticos/modelo/"): (
                200,
                {"disponible": True, "metricas_prueba": {"R2": 0.95}},
            ),
            ("POST", "/api/pronosticos/demanda/"): lambda: self.forecast(json),
            ("PATCH", "/api/usuarios/trabajadores/7/"): (200, dict(WORKER)),
            ("PATCH", "/api/usuarios/trabajadores/7/whatsapp/"): (
                200,
                {**WORKER, "whatsapp": "523531112233"},
            ),
            ("POST", "/api/notificaciones/mensaje-directo/"): lambda: (
                (
                    201,
                    {
                        "mensaje": {
                            **MESSAGE,
                            "estado": "enviado",
                            "destinatario": {
                                "id": 7,
                                "nombre_completo": "Carlos",
                                "whatsapp": "523531112233",
                            },
                        }
                    },
                )
                if json and json.get("texto") != "falla"
                else (
                    502,
                    {
                        "detalle": "No se pudo enviar el WhatsApp: WhatsApp no está vinculado. Ve a Jefatura > WhatsApp y escanea el QR."
                    },
                )
            ),
            ("PATCH", "/api/usuarios/auth/me/"): (200, {**self.user, "whatsapp": "523539998877"}),
            ("GET", "/api/notificaciones/reporte-diario/vista-previa/"): (
                200,
                {
                    "texto": "💧 *H2Optima · Reporte de hoy*",
                    "pronosticos_hoy": 2,
                    "jefe": {"id": 1, "nombre_completo": "José Téllez", "whatsapp": "52353"},
                },
            ),
            ("POST", "/api/notificaciones/reporte-diario/"): (201, {"mensaje": MESSAGE}),
            ("POST", "/api/notificaciones/zona-del-dia/"): (
                201,
                {"mensaje": {**MESSAGE, "estado": "enviado"}},
            ),
            ("GET", "/api/notificaciones/mensajes/"): (200, [MESSAGE]),
            ("GET", "/api/notificaciones/resumen/"): (
                200,
                {
                    "mensajes_hoy": 3,
                    "reportes_hoy": 1,
                    "trabajadores_con_reporte_hoy": [7],
                    "ultimos_7_dias": 9,
                },
            ),
            ("GET", "/api/notificaciones/whatsapp/estado/"): (
                200,
                {"estado": "SCAN_QR_CODE", "numero": None},
            ),
            ("GET", "/api/notificaciones/whatsapp/qr/"): (200, "PNG"),
        }
        route = routes.get((method, path), (404, {"detalle": f"Ruta simulada inexistente {path}"}))
        status, data = route() if callable(route) else route
        return FakeResponse(status, data)

    def login(self, payload):
        if payload["password"] != "Correcta@":
            return 401, {"detalle": "Correo o contraseña incorrectos, o la cuenta está bloqueada."}
        return 200, {
            "token": "jwt-de-prueba",
            "usuario": self.user,
            "destino": "jefatura" if payload["rol"] == "jefe" else "pronostico",
        }

    def forecast(self, payload):
        if payload and payload.get("zona") != "JIQ-CEN":
            return 403, {"detalle": "Solo puedes generar pronósticos para tu región asignada."}
        return 200, {"pronostico_id": 32, "demanda_predicha_m3": 1450.2}


@override_settings(
    USUARIOS_URL="http://ms-usuarios:8000",
    ZONAS_URL="http://ms-zonas:8000",
    PRONOSTICOS_URL="http://ms-pronosticos:8000",
)
class PortalTests(SimpleTestCase):
    def sign_in(self, services, role="trabajador"):
        action = "boss_login" if role == "jefe" else "worker_login"
        prefix = "boss" if role == "jefe" else "worker"
        with patch("portal.api.requests.request", side_effect=services):
            return self.client.post(
                "/cuenta/acceso/",
                {
                    "action": action,
                    f"{prefix}-username": "a@jiquilpan.gob.mx",
                    f"{prefix}-password": "Correcta@",
                },
            )

    def test_home_sends_anonymous_users_to_access(self):
        self.assertRedirects(self.client.get("/"), "/cuenta/acceso/", fetch_redirect_response=False)

    def test_boss_page_requires_session(self):
        response = self.client.get("/cuenta/jefatura/")
        self.assertRedirects(
            response, "/cuenta/acceso/?next=%2Fcuenta%2Fjefatura%2F", fetch_redirect_response=False
        )

    def test_wrong_password_shows_message(self):
        services = FakeServices()
        with patch("portal.api.requests.request", side_effect=services):
            response = self.client.post(
                "/cuenta/acceso/",
                {
                    "action": "worker_login",
                    "worker-username": "a@jiquilpan.gob.mx",
                    "worker-password": "mala",
                },
            )
        self.assertContains(response, "Correo o contraseña incorrectos")

    def test_worker_sees_only_his_region_and_forecast_page(self):
        services = FakeServices()
        response = self.sign_in(services)
        self.assertRedirects(response, "/pronostico/", fetch_redirect_response=False)
        with patch("portal.api.requests.request", side_effect=services):
            page = self.client.get("/pronostico/")
        self.assertContains(page, 'value="JIQ-CEN"')
        self.assertNotContains(page, 'value="JIQ-PAL"')
        self.assertContains(page, 'min="2026-11-15"')
        self.assertIn(
            (
                "POST",
                "http://ms-usuarios:8000/api/usuarios/actividad/",
                {
                    "accion": "VIEW",
                    "modulo": "Pronóstico",
                    "descripcion": "Consultó el módulo de pronóstico.",
                    "servicio": "web",
                },
            ),
            services.calls,
        )

    def test_worker_cannot_open_boss_panel(self):
        services = FakeServices()
        self.sign_in(services)
        with patch("portal.api.requests.request", side_effect=services):
            self.assertEqual(self.client.get("/cuenta/jefatura/").status_code, 403)

    def test_methodology_lists_history(self):
        services = FakeServices()
        self.sign_in(services)
        with patch("portal.api.requests.request", side_effect=services):
            page = self.client.get("/metodologia/")
        self.assertContains(page, "Analizar día")
        self.assertContains(page, "Solo consulta")
        self.assertContains(page, "10 de 10")

    def test_boss_dashboard_workers_and_forecast_pages(self):
        services = FakeServices(user=BOSS)
        self.assertRedirects(
            self.sign_in(services, "jefe"), "/cuenta/jefatura/", fetch_redirect_response=False
        )
        with patch("portal.api.requests.request", side_effect=services):
            dashboard = self.client.get("/cuenta/jefatura/")
            workers = self.client.get("/cuenta/jefatura/personal/?buscar=centro")
            individual = self.client.get("/cuenta/jefatura/personal/7/pronosticos/")
            today = self.client.get("/cuenta/jefatura/pronosticos/hoy/")
            detail = self.client.get("/cuenta/jefatura/personal/7/")
        self.assertContains(dashboard, "Carlos Téllez Ruiz")
        self.assertContains(workers, "Ver y editar")
        self.assertContains(workers, "Centro")
        self.assertContains(workers, ">5 <span>")
        self.assertContains(individual, "Pronósticos individuales")
        self.assertContains(individual, "1400")
        self.assertContains(today, "Todos los pronósticos generados hoy")
        self.assertContains(detail, 'value="JIQ-CEN" selected')

    def test_boss_creates_worker_and_resets_password(self):
        services = FakeServices(user=BOSS)
        self.sign_in(services, "jefe")
        with patch("portal.api.requests.request", side_effect=services):
            created = self.client.post(
                "/cuenta/jefatura/personal/nuevo/",
                {
                    "given_names": "José de Jesús",
                    "paternal_surname": "Téllez",
                    "maternal_surname": "Olloqui",
                    "zone": "JIQ-CEN",
                },
            )
            reset = self.client.post("/cuenta/jefatura/personal/7/", {"action": "reset_password"})
        self.assertContains(created, "Credenciales generadas")
        self.assertContains(created, "Tellez@")
        self.assertContains(reset, "Nueva contraseña temporal")

    def test_browser_api_relays_to_ms_pronosticos(self):
        services = FakeServices()
        self.sign_in(services)
        with patch("portal.api.requests.request", side_effect=services):
            ok = self.client.post(
                "/portal-api/demanda/", {"zona": "JIQ-CEN"}, content_type="application/json"
            )
            denied = self.client.post(
                "/portal-api/demanda/", {"zona": "JIQ-PAL"}, content_type="application/json"
            )
            model = self.client.get("/portal-api/modelo/")
        self.assertEqual(ok.json()["pronostico_id"], 32)
        self.assertEqual(denied.status_code, 403)
        self.assertTrue(model.json()["disponible"])

    def test_browser_api_without_session_returns_401_json(self):
        response = self.client.get("/portal-api/modelo/")
        self.assertEqual(response.status_code, 401)

    def test_friendly_page_when_a_service_is_down(self):
        services = FakeServices()
        self.sign_in(services)
        services.down.add("ms-zonas")
        with patch("portal.api.requests.request", side_effect=services):
            page = self.client.get("/pronostico/")
        self.assertEqual(page.status_code, 503)
        self.assertContains(page, "ms-zonas", status_code=503)

    def test_token_is_renewed_when_the_boss_changes_the_region(self):
        services = FakeServices()
        self.sign_in(services)
        services.user = {**WORKER, "zona": {"codigo": "JIQ-PAL", "nombre": "Las Palmas"}}
        with patch("portal.api.requests.request", side_effect=services):
            page = self.client.get("/pronostico/")
        self.assertContains(page, 'value="JIQ-PAL"')
        self.assertIn(
            ("POST", "http://ms-usuarios:8000/api/usuarios/auth/renovar/", {}), services.calls
        )

    def test_logout_clears_session(self):
        services = FakeServices()
        self.sign_in(services)
        with patch("portal.api.requests.request", side_effect=services):
            self.client.post("/cuenta/cerrar-sesion/")
        self.assertEqual(self.client.get("/pronostico/").status_code, 302)


@override_settings(
    USUARIOS_URL="http://ms-usuarios:8000",
    ZONAS_URL="http://ms-zonas:8000",
    PRONOSTICOS_URL="http://ms-pronosticos:8000",
    NOTIFICACIONES_URL="http://ms-notificaciones:8000",
)
class WhatsAppPortalTests(SimpleTestCase):
    sign_in = PortalTests.sign_in

    def test_worker_sees_daily_report_section_and_sends_it(self):
        services = FakeServices()
        self.sign_in(services)
        with patch("portal.api.requests.request", side_effect=services):
            forecast_page = self.client.get("/pronostico/")
            page = self.client.get("/reporte/")
            preview = self.client.get("/portal-api/reporte/vista-previa/")
            sent = self.client.post(
                "/portal-api/reporte/", {"comentario": "Todo bien"}, content_type="application/json"
            )
        self.assertContains(forecast_page, 'href="/reporte/">Reporte</a>')
        self.assertContains(page, "Enviar reporte de hoy")
        self.assertContains(page, "Mis mensajes con jefatura")
        self.assertContains(page, 'class="nav-active" href="/reporte/"')
        self.assertEqual(preview.json()["pronosticos_hoy"], 2)
        self.assertEqual(sent.json()["mensaje"]["estado"], "simulado")
        self.assertIn(
            (
                "POST",
                "http://ms-notificaciones:8000/api/notificaciones/reporte-diario/",
                {"comentario": "Todo bien"},
            ),
            services.calls,
        )

    def test_boss_does_not_see_report_section(self):
        services = FakeServices(user=BOSS)
        self.sign_in(services, "jefe")
        with patch("portal.api.requests.request", side_effect=services):
            page = self.client.get("/pronostico/")
            report = self.client.get("/reporte/")
        self.assertContains(page, 'href="/reporte/">Reporte</a>')
        self.assertNotContains(page, "Enviar reporte de hoy")
        self.assertContains(report, "Reportes y mensajes de tu equipo")
        self.assertContains(report, "Carlos Téllez Ruiz")
        self.assertContains(report, "Mandar mensaje")
        self.assertContains(report, "Avisar zona del día")
        self.assertNotContains(report, "/cuenta/jefatura/personal/")

    def test_boss_sends_zone_of_the_day_and_updates_region(self):
        services = FakeServices(user=BOSS)
        self.sign_in(services, "jefe")
        with patch("portal.api.requests.request", side_effect=services):
            detail = self.client.get("/cuenta/jefatura/personal/7/")
            sent = self.client.post(
                "/cuenta/jefatura/personal/7/",
                {
                    "action": "send_zone",
                    "zone": "JIQ-PAL",
                    "day": "2026-12-09",
                    "note": "Revisa el tanque",
                    "update_region": "on",
                },
            )
        self.assertContains(detail, "Zona que le toca hoy")
        self.assertContains(sent, "Mensaje enviado por WhatsApp a Carlos Téllez Ruiz")
        patch_call = next(call for call in services.calls if call[0] == "PATCH")
        self.assertEqual(patch_call[2]["zona"], "JIQ-PAL")
        zone_call = next(call for call in services.calls if call[1].endswith("/zona-del-dia/"))
        self.assertEqual(
            zone_call[2],
            {"trabajador": 7, "zona": "JIQ-PAL", "fecha": "2026-12-09", "nota": "Revisa el tanque"},
        )

    def test_boss_whatsapp_page_shows_qr_and_report_board(self):
        services = FakeServices(user=BOSS)
        self.sign_in(services, "jefe")
        with patch("portal.api.requests.request", side_effect=services):
            page = self.client.get("/cuenta/jefatura/whatsapp/")
            qr = self.client.get("/cuenta/jefatura/whatsapp/qr.png")
            saved = self.client.post(
                "/cuenta/jefatura/whatsapp/", {"action": "save_number", "whatsapp": "353 999 8877"}
            )
        self.assertContains(page, "Esperando el escaneo")
        self.assertContains(page, 'id="wa-qr"')
        self.assertContains(page, "Carlos Téllez Ruiz")
        self.assertContains(page, "Conversación con tu equipo")
        self.assertEqual(qr["Content-Type"], "image/png")
        self.assertContains(saved, "Tu número quedó guardado")

    def test_workers_table_marks_todays_report(self):
        services = FakeServices(user=BOSS)
        self.sign_in(services, "jefe")
        with patch("portal.api.requests.request", side_effect=services):
            page = self.client.get("/cuenta/jefatura/personal/")
        self.assertContains(page, "Reporte de hoy enviado")

    def test_boss_sends_direct_message_and_saves_the_number(self):
        services = FakeServices(user=BOSS)
        self.sign_in(services, "jefe")
        with patch("portal.api.requests.request", side_effect=services):
            page = self.client.get("/cuenta/jefatura/personal/7/")
            sent = self.client.post(
                "/cuenta/jefatura/personal/7/",
                {"action": "send_message", "whatsapp": "353 111 2233", "text": "Junta a las 8"},
            )
            failed = self.client.post(
                "/cuenta/jefatura/personal/7/",
                {"action": "send_message", "whatsapp": "353 111 2233", "text": "falla"},
            )
        self.assertContains(page, "Mandar mensaje al número vinculado")
        self.assertContains(sent, "Mensaje enviado por WhatsApp a +523531112233")
        self.assertIn(
            (
                "PATCH",
                "http://ms-usuarios:8000/api/usuarios/trabajadores/7/whatsapp/",
                {"whatsapp": "353 111 2233"},
            ),
            services.calls,
        )
        self.assertContains(failed, "escanea el QR")

    def test_boss_writes_from_the_operator_report_tab_without_leaving_it(self):
        services = FakeServices(user=BOSS)
        self.sign_in(services, "jefe")
        with patch("portal.api.requests.request", side_effect=services):
            sent = self.client.post(
                "/reporte/",
                {
                    "action": "send_message",
                    "trabajador": "7",
                    "whatsapp": "353 111 2233",
                    "text": "Junta a las 8",
                },
            )
            zone = self.client.post(
                "/reporte/",
                {
                    "action": "send_zone",
                    "trabajador": "7",
                    "zone": "JIQ-PAL",
                    "day": "2026-12-09",
                    "note": "",
                },
            )
            history = self.client.get("/reporte/?ver=recibidos")
        self.assertEqual(sent.status_code, 200)
        self.assertContains(sent, "Mensaje enviado por WhatsApp a +523531112233")
        self.assertContains(zone, "Mensaje enviado por WhatsApp a Carlos")
        self.assertContains(history, 'class="active" href="?ver=recibidos#historial"')
        # Reporte recibido: «Carlos → ti», con su avatar y en formato de WhatsApp.
        self.assertContains(history, "<i>→</i> ti")
        self.assertContains(history, 'class="rx-msg is-in kind-reporte_diario"')


@override_settings(
    USUARIOS_URL="http://ms-usuarios:8000",
    ZONAS_URL="http://ms-zonas:8000",
    PRONOSTICOS_URL="http://ms-pronosticos:8000",
    NOTIFICACIONES_URL="http://ms-notificaciones:8000",
)
class AccountSwitchTests(SimpleTestCase):
    """Operador en una pestaña y jefe en otra: nunca se manda con la cuenta equivocada."""

    sign_in = PortalTests.sign_in

    def switch_to_boss_in_another_tab(self, services):
        services.user = BOSS
        self.sign_in(services, "jefe")

    def test_pages_say_who_opened_them_and_session_endpoint_answers(self):
        services = FakeServices()
        self.sign_in(services)
        with patch("portal.api.requests.request", side_effect=services):
            page = self.client.get("/reporte/")
        self.assertContains(page, f'data-session-user="{WORKER["id"]}"')
        self.assertContains(page, "h2optima-session.js")
        self.assertEqual(self.client.get("/cuenta/sesion/").json()["id"], WORKER["id"])

    def test_worker_report_is_not_sent_if_the_boss_logged_in_in_another_tab(self):
        services = FakeServices()
        self.sign_in(services)
        self.switch_to_boss_in_another_tab(services)
        with patch("portal.api.requests.request", side_effect=services):
            sent = self.client.post(
                "/portal-api/reporte/",
                {"comentario": "Todo bien"},
                content_type="application/json",
                HTTP_X_H2O_USUARIO=str(WORKER["id"]),
            )
        self.assertEqual(sent.status_code, 409)
        self.assertTrue(sent.json()["cambio_de_cuenta"])
        self.assertFalse(any("reporte-diario" in call[1] for call in services.calls))

    def test_form_from_the_old_tab_is_rejected(self):
        services = FakeServices()
        self.sign_in(services)
        self.switch_to_boss_in_another_tab(services)
        with patch("portal.api.requests.request", side_effect=services):
            response = self.client.post(
                "/reporte/",
                {"action": "send_message", "_h2o_usuario": str(WORKER["id"])},
            )
        self.assertContains(response, "No se envió nada", status_code=409)
        self.assertFalse(any("mensaje-directo" in call[1] for call in services.calls))


class WhatsAppFormatTests(SimpleTestCase):
    def test_whatsapp_markup_is_rendered_and_html_is_escaped(self):
        from portal.templatetags.h2o_extras import initials, whatsapp, whatsapp_plain

        html = whatsapp("*Trabajador:* Carlos <b>x</b>\n_Enviado desde H2Optima_ snake_case")
        self.assertIn("<strong>Trabajador:</strong>", html)
        self.assertIn("<em>Enviado desde H2Optima</em>", html)
        self.assertIn("&lt;b&gt;", html)
        self.assertIn("snake_case", html)
        self.assertEqual(whatsapp_plain("*Hola*\n_mundo_"), "Hola mundo")
        self.assertEqual(initials("Jose de Jesus Tellez Olloqui"), "JT")
        self.assertEqual(initials("Carlos Daniel Tellez Olloqui"), "CT")


class PerTokenServices(FakeServices):
    """Cada token es de una cuenta distinta (jefe u operador)."""

    def __call__(self, method, url, headers=None, **kwargs):
        token = (headers or {}).get("Authorization", "")
        if token.endswith("jwt-jefe"):
            self.user = BOSS
        elif token.endswith("jwt-trabajador"):
            self.user = WORKER
        return super().__call__(method, url, headers=headers, **kwargs)

    def login(self, payload):
        self.user = BOSS if payload["rol"] == "jefe" else WORKER
        status, data = super().login(payload)
        if status == 200:
            data["token"] = f"jwt-{payload['rol']}"
        return status, data


@override_settings(
    USUARIOS_URL="http://ms-usuarios:8000",
    ZONAS_URL="http://ms-zonas:8000",
    PRONOSTICOS_URL="http://ms-pronosticos:8000",
)
class TwoAccountsAtOnceTests(SimpleTestCase):
    """Jefe y operador abiertos a la vez en la misma dirección (/ y /c/N/)."""

    def sign_in_at(self, services, base, role):
        action = "boss_login" if role == "jefe" else "worker_login"
        prefix = "boss" if role == "jefe" else "worker"
        with patch("portal.api.requests.request", side_effect=services):
            return self.client.post(
                f"{base}/cuenta/acceso/",
                {
                    "action": action,
                    f"{prefix}-username": "a@jiquilpan.gob.mx",
                    f"{prefix}-password": "Correcta@",
                },
            )

    def test_worker_and_boss_keep_their_own_session(self):
        services = PerTokenServices()
        first = self.sign_in_at(services, "", "trabajador")
        self.assertRedirects(first, "/pronostico/", fetch_redirect_response=False)
        second = self.sign_in_at(services, "/c/1", "jefe")
        self.assertRedirects(second, "/c/1/cuenta/jefatura/", fetch_redirect_response=False)
        self.assertIn("sessionid", self.client.cookies)
        self.assertIn("sessionid_1", self.client.cookies)

        self.assertEqual(self.client.get("/cuenta/sesion/").json()["id"], WORKER["id"])
        self.assertEqual(self.client.get("/c/1/cuenta/sesion/").json()["id"], BOSS["id"])

        with patch("portal.api.requests.request", side_effect=services):
            boss_page = self.client.get("/c/1/cuenta/jefatura/")
            worker_page = self.client.get("/pronostico/")
        self.assertContains(boss_page, 'data-base-path="/c/1"')
        self.assertContains(boss_page, 'href="/c/1/pronostico/"')
        self.assertContains(boss_page, 'data-other-account-url="/c/2/cuenta/acceso/"')
        self.assertContains(worker_page, 'data-base-path=""')
        self.assertContains(worker_page, 'data-other-account-url="/c/2/cuenta/acceso/"')
        self.assertContains(worker_page, "+ Otra cuenta")

    def test_worker_report_from_main_tab_still_works_with_boss_open(self):
        services = PerTokenServices()
        self.sign_in_at(services, "", "trabajador")
        self.sign_in_at(services, "/c/1", "jefe")
        with patch("portal.api.requests.request", side_effect=services):
            page = self.client.get("/reporte/", HTTP_X_H2O_USUARIO=str(WORKER["id"]))
        self.assertEqual(page.status_code, 200)
        self.assertContains(page, f'data-session-user="{WORKER["id"]}"')

    def test_logout_in_one_place_keeps_the_other(self):
        services = PerTokenServices()
        self.sign_in_at(services, "", "trabajador")
        self.sign_in_at(services, "/c/1", "jefe")
        with patch("portal.api.requests.request", side_effect=services):
            response = self.client.post("/c/1/cuenta/cerrar-sesion/")
        self.assertRedirects(response, "/c/1/cuenta/acceso/", fetch_redirect_response=False)
        self.assertEqual(self.client.get("/c/1/cuenta/sesion/").json().get("id"), None)
        self.assertEqual(self.client.get("/cuenta/sesion/").json()["id"], WORKER["id"])

    def test_place_without_session_goes_to_its_own_login(self):
        self.assertRedirects(self.client.get("/c/3"), "/c/3/", fetch_redirect_response=False)
        self.assertRedirects(
            self.client.get("/c/3/"), "/c/3/cuenta/acceso/", fetch_redirect_response=False
        )
        page = self.client.get("/c/3/cuenta/acceso/")
        self.assertEqual(page.status_code, 200)
        self.assertEqual(self.client.get("/cuenta/acceso/").status_code, 200)


@override_settings(
    USUARIOS_URL="http://ms-usuarios:8000",
    ZONAS_URL="http://ms-zonas:8000",
    PRONOSTICOS_URL="http://ms-pronosticos:8000",
    H2O_SESION_POR_VENTANA=True,
)
class EachWindowItsOwnSessionTests(SimpleTestCase):
    """Como en internet: cada inicio de sesión abre su ventana y no cierra las demás."""

    sign_in_at = TwoAccountsAtOnceTests.sign_in_at

    def test_each_login_gets_its_own_window(self):
        services = PerTokenServices()
        worker = self.sign_in_at(services, "", "trabajador")
        self.assertRedirects(worker, "/c/1/pronostico/", fetch_redirect_response=False)
        boss = self.sign_in_at(services, "", "jefe")
        self.assertRedirects(boss, "/c/2/cuenta/jefatura/", fetch_redirect_response=False)

        self.assertEqual(self.client.get("/c/1/cuenta/sesion/").json()["id"], WORKER["id"])
        self.assertEqual(self.client.get("/c/2/cuenta/sesion/").json()["id"], BOSS["id"])
        self.assertIsNone(self.client.get("/cuenta/sesion/").json()["id"])

        page = self.client.get("/cuenta/acceso/")
        self.assertContains(page, "Ya abiertas en este navegador")
        self.assertContains(page, 'href="/c/1/"')
        self.assertContains(page, 'href="/c/2/"')
        self.assertLess(len(self.client.cookies.output()), 8000)

    def test_logout_in_one_window_keeps_the_others(self):
        services = PerTokenServices()
        self.sign_in_at(services, "", "trabajador")
        self.sign_in_at(services, "", "jefe")
        with patch("portal.api.requests.request", side_effect=services):
            self.client.post("/c/2/cuenta/cerrar-sesion/")
        self.assertIsNone(self.client.get("/c/2/cuenta/sesion/").json()["id"])
        self.assertEqual(self.client.get("/c/1/cuenta/sesion/").json()["id"], WORKER["id"])
        with patch("portal.api.requests.request", side_effect=services):
            again = self.sign_in_at(services, "", "jefe")
        self.assertRedirects(again, "/c/2/cuenta/jefatura/", fetch_redirect_response=False)

    def test_login_inside_an_empty_window_stays_there(self):
        services = PerTokenServices()
        response = self.sign_in_at(services, "/c/5", "jefe")
        self.assertRedirects(response, "/c/5/cuenta/jefatura/", fetch_redirect_response=False)

    def test_other_account_link_opens_a_new_login(self):
        services = PerTokenServices()
        self.sign_in_at(services, "", "trabajador")
        with patch("portal.api.requests.request", side_effect=services):
            page = self.client.get("/c/1/pronostico/")
        self.assertContains(page, 'data-other-account-url="/cuenta/acceso/?otra=1"')
        login = self.client.get("/c/1/cuenta/acceso/?otra=1")
        self.assertEqual(login.status_code, 200)
