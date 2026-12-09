"""Comunicación con otros microservicios."""

import logging

import requests
from django.conf import settings

logger = logging.getLogger(__name__)


class ServiceUnavailable(RuntimeError):
    """El microservicio remoto no respondió."""


def fetch_zone(zone_code, token):
    """Consulta una zona en ms-zonas. Devuelve el diccionario o None si no existe."""
    url = f"{settings.ZONAS_URL}/api/zonas/zonas/{zone_code}/"
    try:
        response = requests.get(
            url,
            headers={"Authorization": f"Bearer {token}"},
            timeout=settings.SERVICE_TIMEOUT_SECONDS,
        )
    except requests.RequestException as error:
        logger.warning("ms-zonas no respondió: %s", error)
        raise ServiceUnavailable("El servicio de zonas no está disponible.") from error
    if response.status_code == 404:
        return None
    if response.status_code >= 400:
        raise ServiceUnavailable(f"ms-zonas respondió {response.status_code}.")
    return response.json()
