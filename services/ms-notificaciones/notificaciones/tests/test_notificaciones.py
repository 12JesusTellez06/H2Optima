from datetime import date, timedelta
from unittest.mock import MagicMock, patch

import requests
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APITestCase

from notificaciones import clients, texts, waha
from notificaciones.models import Message

from .tokens import make_token

WORKER = {
    "id": 7,
    "nombres": "Diego",
    "nombre_completo": "Diego Lomelí Contreras",
    "zona": {"codigo": "JIQ-CEN", "nombre": "Centro"},
    "whatsapp": "523531112233",
}
BOSS = {"id": 1, "nombre_completo": "José de Jesús Téllez Olloqui", "whatsapp": "523539998877"}
TOMORROW = (timezone.localdate() + timedelta(days=1)).isoformat()
FORECASTS = [
    {
        "id": 12,
        "zona": {"nombre": "Centro"},
        "fecha_objetivo": TOMORROW,
        "demanda_m3": 1496.6,
        "presion": "media",
        "modo": "automatico",
        "inferior_m3": 1410.0,
        "superior_m3": 1583.0,
        "procedencia": {"valvula": {"minutos": 643, "caudal_lps": 26.1}},
    },
    {
        "id": 13,
        "zona": {"nombre": "Centro"},
        "fecha_objetivo": TOMORROW,
        "demanda_m3": 1320.0,
        "presion": "normal",
        "modo": "manual",
    },
]


def response(status_code, data):
    mock = MagicMock(status_code=status_code, ok=status_code < 400, content=b"x")
    mock.json.return_value = data
    mock.text = str(data)
    return mock


class TextTests(APITestCase):
    def test_daily_report_lists_folios_and_total(self):
        text = texts.daily_report(
            worker=WORKER,
            forecasts=FORECASTS,
            today=date(2026, 12, 8),
            comment="Fuga en calle Hidalgo",
        )
        self.assertIn("Reporte de hoy", text)
        self.assertIn("Diego Lomelí Contreras", text)
        self.assertIn("Martes 8 de diciembre de 2026", text)
        self.assertIn("Folio #12", text)
        self.assertIn("2,817 m³", text)
        self.assertIn("Fuga en calle Hidalgo", text)

    def test_single_tandeo_report_has_details_and_valve_time(self):
        text = texts.daily_report(
            worker=WORKER,
            forecasts=[FORECASTS[0]],
            today=date(2026, 12, 8),
            single=True,
            total_today=2,
        )
        self.assertIn("Reporte de tandeo", text)
        self.assertIn("*Tandeo · Folio #12*", text)
        self.assertIn("Llave abierta: *10 h 43 min* (26.1 L/s)", text)
        self.assertIn("1,410 – 1,583 m³", text)
        self.assertIn("Hoy generó 2 tandeos", text)
        self.assertNotIn("Folio #13", text)

    def test_all_tandeos_list_valve_time_when_available(self):
        text = texts.daily_report(worker=WORKER, forecasts=FORECASTS, today=date(2026, 12, 8))
        self.assertIn("Tandeos de hoy: 2", text)
        self.assertIn("🚰 Llave abierta: 10 h 43 min", text)

    def test_zone_message_greets_worker_by_first_name(self):
        text = texts.zone_of_the_day(
            worker=WORKER,
            zone={"codigo": "JIQ-PAL", "nombre": "Las Palmas"},
            boss_name="José",
            day=date(2026, 12, 9),
            note="Revisa el tanque",
        )
        self.assertIn("Hola Diego", text)
        self.assertIn("*Las Palmas* (JIQ-PAL)", text)
        self.assertIn("miércoles 9 de diciembre", text)


@patch("notificaciones.clients.record_activity")
@patch("notificaciones.clients.my_forecasts_today", return_value=FORECASTS)
@patch("notificaciones.clients.me", return_value=WORKER)
class DailyReportTests(APITestCase):
    def setUp(self):
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {make_token(user_id=7)}")

    @patch("notificaciones.clients.my_boss", return_value=BOSS)
    def test_preview_does_not_send(self, boss, me, forecasts, activity):
        result = self.client.get("/api/notificaciones/reporte-diario/vista-previa/")
        self.assertEqual(result.data["pronosticos_hoy"], 2)
        self.assertEqual(result.data["jefe"]["id"], 1)
        self.assertEqual(Message.objects.count(), 0)

    @patch("notificaciones.clients.my_boss", return_value=BOSS)
    def test_preview_lists_tandeos_to_choose_and_can_show_one(self, boss, me, forecasts, activity):
        result = self.client.get("/api/notificaciones/reporte-diario/vista-previa/?folio=12")
        self.assertEqual(result.status_code, 200, result.content)
        self.assertEqual([item["id"] for item in result.data["pronosticos"]], [12, 13])
        self.assertEqual(result.data["pronosticos"][0]["llave"], "10 h 43 min")
        self.assertEqual(result.data["seleccion"], 12)
        self.assertIn("Folio #12", result.data["texto"])
        self.assertNotIn("Folio #13", result.data["texto"])

    @patch("notificaciones.clients.my_boss", return_value=BOSS)
    def test_report_can_send_only_one_tandeo(self, boss, me, forecasts, activity):
        result = self.client.post(
            "/api/notificaciones/reporte-diario/", {"folio": 13}, format="json"
        )
        self.assertEqual(result.status_code, 201, result.content)
        message = Message.objects.get()
        self.assertIn("Folio #13", message.text)
        self.assertNotIn("Folio #12", message.text)
        self.assertIn("solo el folio #13", activity.call_args.kwargs["description"])
        self.assertEqual(activity.call_args.kwargs["metadata"]["forecasts"], [13])

    @patch("notificaciones.clients.my_boss", return_value=BOSS)
    def test_folio_from_someone_else_or_other_day_is_rejected(self, boss, me, forecasts, activity):
        result = self.client.post(
            "/api/notificaciones/reporte-diario/", {"folio": 99}, format="json"
        )
        self.assertEqual(result.status_code, 404)
        self.assertEqual(Message.objects.count(), 0)
        preview = self.client.get("/api/notificaciones/reporte-diario/vista-previa/?folio=abc")
        self.assertEqual(preview.status_code, 400)

    @patch("notificaciones.clients.my_boss", return_value=BOSS)
    def test_report_is_simulated_without_whatsapp(self, boss, me, forecasts, activity):
        result = self.client.post(
            "/api/notificaciones/reporte-diario/", {"comentario": "Todo bien"}, format="json"
        )
        self.assertEqual(result.status_code, 201, result.content)
        message = Message.objects.get()
        self.assertEqual(message.status, "simulado")
        self.assertEqual(message.phone, "523539998877")
        self.assertIn("Todo bien", message.text)
        self.assertIn("Envió su reporte de hoy", activity.call_args.kwargs["description"])

    @override_settings(NOTIF_MODO="waha", WAHA_API_KEY="clave")
    @patch(
        "notificaciones.waha.requests.post",
        return_value=response(201, {"id": "true_521353@c.us_ABC"}),
    )
    @patch(
        "notificaciones.waha.requests.get",
        side_effect=lambda url, **kwargs: (
            response(200, {"status": "WORKING", "me": {"id": "5213531356850@c.us"}})
            if url.endswith("/api/sessions/default")
            else response(200, {"numberExists": True, "chatId": "5213539998877@c.us"})
        ),
    )
    @patch("notificaciones.clients.my_boss", return_value=BOSS)
    def test_report_is_sent_with_waha(self, boss, get, post, me, forecasts, activity):
        result = self.client.post("/api/notificaciones/reporte-diario/", {}, format="json")
        self.assertEqual(result.status_code, 201, result.content)
        sent = post.call_args.kwargs
        self.assertEqual(sent["json"]["chatId"], "5213539998877@c.us")
        self.assertEqual(sent["headers"]["X-Api-Key"], "clave")
        self.assertEqual(Message.objects.get().status, "enviado")

    @override_settings(NOTIF_MODO="waha")
    @patch("notificaciones.waha.requests.get", side_effect=requests.ConnectionError("apagado"))
    @patch("notificaciones.clients.my_boss", return_value=BOSS)
    def test_failure_is_saved_when_waha_is_off(self, boss, get, me, forecasts, activity):
        result = self.client.post("/api/notificaciones/reporte-diario/", {}, format="json")
        self.assertEqual(result.status_code, 502)
        self.assertIn("waha", result.data["detalle"])
        self.assertEqual(Message.objects.get().status, "fallido")
        self.assertFalse(activity.call_args.kwargs["successful"])

    @patch(
        "notificaciones.clients.my_boss",
        side_effect=clients.ServiceError(
            404, {"detalle": "Ningún jefe ha registrado su WhatsApp todavía."}
        ),
    )
    def test_without_boss_whatsapp_returns_409(self, boss, me, forecasts, activity):
        result = self.client.post("/api/notificaciones/reporte-diario/", {}, format="json")
        self.assertEqual(result.status_code, 409)
        self.assertEqual(Message.objects.count(), 0)


@patch("notificaciones.clients.record_activity")
class ZoneOfTheDayTests(APITestCase):
    def use(self, **kwargs):
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {make_token(**kwargs)}")

    def test_only_boss_can_assign(self, activity):
        self.use(user_id=7)
        result = self.client.post(
            "/api/notificaciones/zona-del-dia/", {"trabajador": 7, "zona": "JIQ-PAL"}, format="json"
        )
        self.assertEqual(result.status_code, 403)

    @patch(
        "notificaciones.clients.zone", return_value={"codigo": "JIQ-PAL", "nombre": "Las Palmas"}
    )
    @patch("notificaciones.clients.worker", return_value=WORKER)
    def test_boss_sends_zone_to_worker(self, worker, zone, activity):
        self.use(user_id=1, role="jefe", zone=None, name="José Téllez")
        result = self.client.post(
            "/api/notificaciones/zona-del-dia/",
            {"trabajador": 7, "zona": "JIQ-PAL", "nota": "Lleva bitácora"},
            format="json",
        )
        self.assertEqual(result.status_code, 201, result.content)
        message = Message.objects.get()
        self.assertEqual((message.recipient_id, message.zone_name), (7, "Las Palmas"))
        self.assertIn("— José Téllez, Jefatura", message.text)

    @patch(
        "notificaciones.clients.zone", return_value={"codigo": "JIQ-PAL", "nombre": "Las Palmas"}
    )
    @patch("notificaciones.clients.worker", return_value={**WORKER, "whatsapp": ""})
    def test_worker_without_whatsapp(self, worker, zone, activity):
        self.use(user_id=1, role="jefe", zone=None)
        result = self.client.post(
            "/api/notificaciones/zona-del-dia/", {"trabajador": 7, "zona": "JIQ-PAL"}, format="json"
        )
        self.assertEqual(result.status_code, 409)


class HistoryAndSessionTests(APITestCase):
    def setUp(self):
        for sender, recipient in ((7, 1), (1, 7), (8, 1)):
            Message.objects.create(
                kind="reporte_diario",
                sender_id=sender,
                sender_name="x",
                sender_role="trabajador",
                recipient_id=recipient,
                recipient_name="y",
                phone="52",
                text="t",
                status="enviado",
            )

    def test_worker_sees_only_his_messages_and_boss_sees_all(self):
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {make_token(user_id=7)}")
        self.assertEqual(len(self.client.get("/api/notificaciones/mensajes/?usuario=8").data), 2)
        self.client.credentials(
            HTTP_AUTHORIZATION=f"Bearer {make_token(user_id=1, role='jefe', zone=None)}"
        )
        self.assertEqual(len(self.client.get("/api/notificaciones/mensajes/").data), 3)
        self.assertEqual(
            self.client.get("/api/notificaciones/resumen/").data["trabajadores_con_reporte_hoy"],
            [1, 7, 8],
        )

    @override_settings(NOTIF_MODO="waha")
    @patch("notificaciones.waha.requests.get", return_value=response(404, {}))
    def test_status_without_session(self, get):
        self.client.credentials(
            HTTP_AUTHORIZATION=f"Bearer {make_token(user_id=1, role='jefe', zone=None)}"
        )
        self.assertEqual(
            self.client.get("/api/notificaciones/whatsapp/estado/").data["estado"], "SIN_SESION"
        )


@patch("notificaciones.clients.record_activity")
class DirectMessageTests(APITestCase):
    def setUp(self):
        self.client.credentials(
            HTTP_AUTHORIZATION=f"Bearer {make_token(user_id=1, role='jefe', zone=None, name='José Téllez')}"
        )

    @patch("notificaciones.clients.worker", return_value=WORKER)
    def test_boss_sends_free_text(self, worker, activity):
        result = self.client.post(
            "/api/notificaciones/mensaje-directo/",
            {"trabajador": 7, "texto": "Mañana hay junta a las 8"},
            format="json",
        )
        self.assertEqual(result.status_code, 201, result.content)
        message = Message.objects.get()
        self.assertEqual(message.kind, "mensaje_directo")
        self.assertIn("Hola Diego:", message.text)
        self.assertIn("Mañana hay junta a las 8", message.text)

    @override_settings(NOTIF_MODO="waha")
    @patch(
        "notificaciones.waha.requests.get", return_value=response(200, {"status": "SCAN_QR_CODE"})
    )
    @patch("notificaciones.clients.worker", return_value=WORKER)
    def test_explains_that_whatsapp_is_not_linked(self, worker, get, activity):
        result = self.client.post(
            "/api/notificaciones/mensaje-directo/",
            {"trabajador": 7, "texto": "Hola"},
            format="json",
        )
        self.assertEqual(result.status_code, 502)
        self.assertIn("escanea el QR", result.data["detalle"])
        self.assertEqual(Message.objects.get().status, "fallido")


class StartSessionTests(TestCase):
    """El QR vuelve a salir aunque la sesión anterior se haya quedado en FAILED."""

    def run_start(self, first_status):
        statuses = [first_status, "STARTING"]

        def fake_get(url, **kwargs):
            status = statuses.pop(0) if statuses else "SCAN_QR_CODE"
            if status is None:
                return response(404, {})
            return response(200, {"status": status})

        with (
            override_settings(NOTIF_MODO="waha", WAHA_URL="http://waha:3000"),
            patch("notificaciones.waha.requests.get", side_effect=fake_get),
            patch("notificaciones.waha.requests.post", return_value=response(201, {})) as post,
        ):
            result = waha.start_session()
        return result, [call.args[0] for call in post.call_args_list]

    def test_failed_session_is_restarted(self):
        result, urls = self.run_start("FAILED")
        self.assertEqual(urls, ["http://waha:3000/api/sessions/default/restart"])
        self.assertEqual(result["estado"], "STARTING")

    def test_stopped_session_is_started(self):
        _, urls = self.run_start("STOPPED")
        self.assertEqual(urls, ["http://waha:3000/api/sessions/default/start"])

    def test_missing_session_is_created(self):
        _, urls = self.run_start(None)
        self.assertEqual(urls, ["http://waha:3000/api/sessions"])

    def test_session_waiting_for_qr_is_left_alone(self):
        _, urls = self.run_start("SCAN_QR_CODE")
        self.assertEqual(urls, [])
