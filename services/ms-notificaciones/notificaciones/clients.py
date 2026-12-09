"""Llamadas a los otros microservicios (siempre con el token del usuario)."""

import logging

import requests
from django.conf import settings

logger = logging.getLogger(__name__)


class ServiceUnavailable(RuntimeError):
    def __init__(self, service):
        super().__init__(f"El servicio {service} no está disponible en este momento.")
        self.service = service


class ServiceError(RuntimeError):
    def __init__(self, status_code, data):
        super().__init__(f"Error {status_code}")
        self.status_code = status_code
        self.data = data if isinstance(data, dict) else {"detalle": str(data)}


def _call(service, method, url, token, *, client_ip=None, **kwargs):
    headers = {"Authorization": f"Bearer {token}"}
    if client_ip:
        headers["X-Forwarded-For"] = client_ip
    try:
        response = requests.request(
            method, url, headers=headers, timeout=settings.SERVICE_TIMEOUT_SECONDS, **kwargs
        )
    except requests.RequestException as error:
        logger.warning("%s no respondió: %s", service, error)
        raise ServiceUnavailable(service) from error
    if response.status_code >= 500:
        raise ServiceUnavailable(service)
    try:
        data = response.json()
    except ValueError:
        data = {"detalle": response.text[:300]}
    if response.status_code >= 400:
        raise ServiceError(response.status_code, data)
    return data


def my_boss(token):
    return _call(
        "ms-usuarios", "GET", f"{settings.USUARIOS_URL}/api/usuarios/contactos/mi-jefe/", token
    )


def me(token):
    return _call("ms-usuarios", "GET", f"{settings.USUARIOS_URL}/api/usuarios/auth/me/", token)


def worker(worker_id, token):
    return _call(
        "ms-usuarios",
        "GET",
        f"{settings.USUARIOS_URL}/api/usuarios/trabajadores/{worker_id}/",
        token,
    )


def zone(code, token):
    return _call("ms-zonas", "GET", f"{settings.ZONAS_URL}/api/zonas/zonas/{code}/", token)


def my_forecasts_today(token):
    return _call(
        "ms-pronosticos",
        "GET",
        f"{settings.PRONOSTICOS_URL}/api/pronosticos/registros/mios/",
        token,
        params={"alcance": "hoy"},
    )


def record_activity(token, *, client_ip, description, successful=True, metadata=None):
    try:
        _call(
            "ms-usuarios",
            "POST",
            f"{settings.USUARIOS_URL}/api/usuarios/actividad/",
            token,
            client_ip=client_ip,
            json={
                "accion": "MESSAGE",
                "modulo": "WhatsApp",
                "descripcion": description,
                "exitoso": successful,
                "metadatos": metadata or {},
                "servicio": "ms-notificaciones",
            },
        )
    except (ServiceUnavailable, ServiceError) as error:
        logger.warning("No se pudo registrar la actividad: %s", error)
