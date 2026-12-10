"""Conexión con WAHA (WhatsApp HTTP API).

WAHA corre en su propio contenedor (devlikeapro/waha). Por dentro abre
WhatsApp Web con un celular vinculado por QR y expone una API REST:
este módulo solo hace peticiones HTTP a esa API.
"""

import logging

import requests
from django.conf import settings

logger = logging.getLogger(__name__)


class WhatsAppError(RuntimeError):
    """WAHA no está disponible o rechazó el mensaje."""


def _headers():
    return {"X-Api-Key": settings.WAHA_API_KEY} if settings.WAHA_API_KEY else {}


def _url(path):
    return f"{settings.WAHA_URL}{path}"


def is_simulated():
    return settings.NOTIF_MODO != "waha"


STATUS_HELP = {
    "WAHA_APAGADO": "El contenedor waha no responde. Revisa que esté encendido en Docker Desktop.",
    "API_KEY_INVALIDA": "WAHA rechazó la clave: WAHA_API_KEY de .env no coincide con la de waha.",
    "SIN_SESION": "WhatsApp no está vinculado. Ve a Jefatura > WhatsApp y escanea el QR.",
    "SCAN_QR_CODE": "WhatsApp no está vinculado. Ve a Jefatura > WhatsApp y escanea el QR.",
    "STARTING": "WhatsApp se está iniciando. Espera unos segundos y vuelve a intentar.",
    "STOPPED": "La sesión de WhatsApp está detenida. Ve a Jefatura > WhatsApp e iníciala.",
    "FAILED": "La sesión de WhatsApp falló. Desvincula y vuelve a escanear el QR.",
}


def ensure_ready():
    """Confirma que la sesión esté conectada antes de enviar; si no, explica qué hacer."""
    state = session_status()["estado"]
    if state != "WORKING":
        raise WhatsAppError(STATUS_HELP.get(state, f"WhatsApp no está listo (estado {state})."))


def send_text(phone, text):
    """Envía un texto y devuelve el id del mensaje en WhatsApp."""
    ensure_ready()
    session = settings.WAHA_SESSION
    timeout = settings.WAHA_TIMEOUT_SECONDS
    digits = "".join(character for character in phone if character.isdigit())
    chat_id = f"{digits}@c.us"
    try:
        # WhatsApp registra muchos celulares de México como 521...; WAHA dice el chatId real.
        check = requests.get(
            _url("/api/contacts/check-exists"),
            params={"phone": digits, "session": session},
            headers=_headers(),
            timeout=timeout,
        )
        if check.ok:
            data = check.json()
            if data.get("numberExists") is False:
                raise WhatsAppError(f"El número {digits} no tiene WhatsApp.")
            chat_id = data.get("chatId") or chat_id
        response = requests.post(
            _url("/api/sendText"),
            json={"session": session, "chatId": chat_id, "text": text},
            headers=_headers(),
            timeout=timeout,
        )
    except requests.RequestException as error:
        raise WhatsAppError(
            "No se pudo conectar con WAHA. Revisa que el contenedor waha esté encendido."
        ) from error
    if response.status_code == 401:
        raise WhatsAppError(STATUS_HELP["API_KEY_INVALIDA"])
    if response.status_code >= 300:
        raise WhatsAppError(f"WAHA respondió {response.status_code}: {response.text[:200]}")
    data = response.json() if response.content else {}
    message_id = data.get("id")
    if isinstance(message_id, dict):
        message_id = message_id.get("_serialized") or message_id.get("id")
    logger.info("WhatsApp enviado a %s", chat_id)
    return str(message_id or "")


def session_status():
    """Estado de la sesión: WORKING, SCAN_QR_CODE, STARTING, STOPPED, SIN_SESION o WAHA_APAGADO."""
    if is_simulated():
        return {"estado": "SIMULADO", "numero": None, "nombre": None}
    try:
        response = requests.get(
            _url(f"/api/sessions/{settings.WAHA_SESSION}"), headers=_headers(), timeout=8
        )
    except requests.RequestException:
        return {"estado": "WAHA_APAGADO", "numero": None, "nombre": None}
    if response.status_code == 404:
        return {"estado": "SIN_SESION", "numero": None, "nombre": None}
    if response.status_code == 401:
        return {"estado": "API_KEY_INVALIDA", "numero": None, "nombre": None}
    data = response.json()
    me = data.get("me") or {}
    number = (me.get("id") or "").split("@")[0] or None
    return {
        "estado": data.get("status", "DESCONOCIDO"),
        "numero": number,
        "nombre": me.get("pushName"),
    }


def start_session():
    """Crea, arranca o reinicia la sesión para que WAHA muestre un QR nuevo.

    Si nadie escanea a tiempo, WAHA deja la sesión en FAILED o STOPPED y ya
    no genera QR; por eso en esos casos se reinicia en lugar de solo
    "arrancarla" (que WAHA ignora si la sesión ya existe).
    """
    session = settings.WAHA_SESSION
    try:
        current = requests.get(_url(f"/api/sessions/{session}"), headers=_headers(), timeout=8)
        if current.status_code == 404:
            requests.post(
                _url("/api/sessions"),
                json={"name": session, "start": True},
                headers=_headers(),
                timeout=15,
            )
        elif current.status_code < 300:
            status = (current.json() or {}).get("status", "")
            if status in ("WORKING", "SCAN_QR_CODE", "STARTING"):
                return session_status()
            action = "start" if status == "STOPPED" else "restart"
            started = requests.post(
                _url(f"/api/sessions/{session}/{action}"), headers=_headers(), timeout=15
            )
            if started.status_code >= 300 and action == "start":
                requests.post(
                    _url(f"/api/sessions/{session}/restart"), headers=_headers(), timeout=15
                )
    except requests.RequestException as error:
        raise WhatsAppError("No se pudo conectar con WAHA.") from error
    return session_status()


def qr_image():
    """Devuelve el código QR como PNG para vincular el celular."""
    try:
        response = requests.get(
            _url(f"/api/{settings.WAHA_SESSION}/auth/qr"),
            params={"format": "image"},
            headers={**_headers(), "Accept": "image/png"},
            timeout=15,
        )
    except requests.RequestException as error:
        raise WhatsAppError("No se pudo conectar con WAHA.") from error
    if response.status_code >= 300:
        raise WhatsAppError(
            "El QR todavía no está disponible. Inicia la sesión y espera unos segundos."
        )
    return response.content


def logout():
    try:
        requests.post(
            _url(f"/api/sessions/{settings.WAHA_SESSION}/logout"), headers=_headers(), timeout=15
        )
    except requests.RequestException as error:
        raise WhatsAppError("No se pudo conectar con WAHA.") from error
    return session_status()
