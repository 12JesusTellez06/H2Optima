"""Llamadas HTTP a los otros microservicios.

Cada llamada reenvía el token del usuario, de modo que cada servicio aplica
sus propias reglas de permisos.
"""

import logging

import requests
from django.conf import settings

logger = logging.getLogger(__name__)


class ServiceUnavailable(RuntimeError):
    def __init__(self, service):
        super().__init__(f"El servicio {service} no está disponible en este momento.")
        self.service = service


class ServiceError(RuntimeError):
    """El servicio respondió con un error que debe devolverse al cliente."""

    def __init__(self, status_code, data):
        super().__init__(f"Error {status_code}")
        self.status_code = status_code
        self.data = data


def _headers(token, client_ip=None):
    headers = {"Authorization": f"Bearer {token}"}
    if client_ip:
        headers["X-Forwarded-For"] = client_ip
    return headers


def _call(service, method, url, token, *, client_ip=None, **kwargs):
    try:
        response = requests.request(
            method,
            url,
            headers=_headers(token, client_ip),
            timeout=settings.SERVICE_TIMEOUT_SECONDS,
            **kwargs,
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


def get_zone(code, token):
    return _call("ms-zonas", "GET", f"{settings.ZONAS_URL}/api/zonas/zonas/{code}/", token)


def get_zone_features(code, target_date, token):
    params = {"fecha": target_date.isoformat()} if target_date else {}
    return _call(
        "ms-zonas",
        "GET",
        f"{settings.ZONAS_URL}/api/zonas/zonas/{code}/variables/",
        token,
        params=params,
    )


def predict_demand(values, token):
    return _call("ms-ia", "POST", f"{settings.IA_URL}/api/ia/predecir", token, json=values)


def get_model_status(token):
    return _call("ms-ia", "GET", f"{settings.IA_URL}/api/ia/modelo", token)


def record_activity(token, *, client_ip, description, successful=True, metadata=None):
    """Registra la acción en la bitácora de ms-usuarios. Nunca interrumpe el flujo."""
    try:
        _call(
            "ms-usuarios",
            "POST",
            f"{settings.USUARIOS_URL}/api/usuarios/actividad/",
            token,
            client_ip=client_ip,
            json={
                "accion": "FORECAST",
                "modulo": "Pronóstico",
                "descripcion": description,
                "exitoso": successful,
                "metadatos": metadata or {},
                "servicio": "ms-pronosticos",
            },
        )
    except (ServiceUnavailable, ServiceError) as error:
        logger.warning("No se pudo registrar la actividad: %s", error)
