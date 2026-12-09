"""Cliente HTTP del portal hacia los microservicios.

Todas las páginas obtienen sus datos aquí.  Cada llamada reenvía el token del
usuario y la IP real del navegador (para la bitácora).
"""

import logging

import requests
from django.conf import settings
from django.utils.dateparse import parse_date, parse_datetime

logger = logging.getLogger(__name__)

DATE_KEYS = {
    "fecha",
    "creado",
    "ultimo_acceso",
    "ultima_actividad",
    "fecha_objetivo",
    "fecha_minima",
    "fecha_maxima",
    "expira",
}


class ServiceUnavailable(RuntimeError):
    def __init__(self, service):
        super().__init__(f"El microservicio {service} no está disponible en este momento.")
        self.service = service


class ApiError(RuntimeError):
    def __init__(self, status_code, data):
        super().__init__(f"Error {status_code}: {data}")
        self.status_code = status_code
        self.data = data if isinstance(data, dict) else {"detalle": str(data)}

    @property
    def message(self):
        if "detalle" in self.data:
            return str(self.data["detalle"])
        if "detail" in self.data:
            return str(self.data["detail"])
        return " ".join(
            f"{key}: {' '.join(map(str, value)) if isinstance(value, list) else value}"
            for key, value in self.data.items()
        )


class Unauthorized(ApiError):
    """Token ausente, inválido, expirado o cuenta bloqueada."""


SERVICES = {
    "ms-usuarios": lambda: settings.USUARIOS_URL,
    "ms-zonas": lambda: settings.ZONAS_URL,
    "ms-pronosticos": lambda: settings.PRONOSTICOS_URL,
    "ms-notificaciones": lambda: settings.NOTIFICACIONES_URL,
}


def client_ip(request):
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR", "")
    return forwarded.split(",")[0].strip() if forwarded else request.META.get("REMOTE_ADDR", "")


def call(service, method, path, *, request=None, token=None, raw=False, **kwargs):
    """Llama a un microservicio y devuelve su JSON (o lanza una excepción clara).

    Con raw=True devuelve los bytes de la respuesta (por ejemplo, la imagen del QR).
    """
    headers = {}
    token = token or (request.session.get("token") if request is not None else None)
    if token:
        headers["Authorization"] = f"Bearer {token}"
    if request is not None:
        headers["X-Forwarded-For"] = client_ip(request)
    url = f"{SERVICES[service]()}{path}"
    try:
        response = requests.request(
            method, url, headers=headers, timeout=settings.SERVICE_TIMEOUT_SECONDS, **kwargs
        )
    except requests.RequestException as error:
        logger.warning("%s no respondió (%s): %s", service, url, error)
        raise ServiceUnavailable(service) from error
    if response.status_code in (503, 504):
        raise ServiceUnavailable(service)
    if raw and response.status_code < 400:
        return response.content
    try:
        data = response.json()
    except ValueError:
        data = {"detalle": response.text[:300]}
    if response.status_code == 401:
        raise Unauthorized(401, data)
    if response.status_code >= 400:
        raise ApiError(response.status_code, data)
    return data


def with_dates(value):
    """Convierte fechas ISO en objetos date/datetime para usar el filtro |date."""
    if isinstance(value, list):
        return [with_dates(item) for item in value]
    if isinstance(value, dict):
        converted = {}
        for key, item in value.items():
            if key in DATE_KEYS and isinstance(item, str):
                converted[key] = parse_datetime(item) if "T" in item else parse_date(item)
            else:
                converted[key] = with_dates(item)
        return converted
    return value


# ---------------------------------------------------------------- ms-usuarios


def login(request, email, password, role):
    return call(
        "ms-usuarios",
        "POST",
        "/api/usuarios/auth/login/",
        request=request,
        token="",
        json={"email": email, "password": password, "rol": role},
    )


def me(request):
    return call("ms-usuarios", "GET", "/api/usuarios/auth/me/", request=request)


def refresh_token(request):
    return call("ms-usuarios", "POST", "/api/usuarios/auth/renovar/", request=request, json={})


def logout(request):
    return call("ms-usuarios", "POST", "/api/usuarios/auth/logout/", request=request)


def record_view(request, module, description):
    try:
        call(
            "ms-usuarios",
            "POST",
            "/api/usuarios/actividad/",
            request=request,
            json={
                "accion": "VIEW",
                "modulo": module,
                "descripcion": description,
                "servicio": "web",
            },
        )
    except (ServiceUnavailable, ApiError) as error:
        logger.warning("No se registró la consulta: %s", error)


def users_summary(request):
    return call("ms-usuarios", "GET", "/api/usuarios/resumen/", request=request)


def workers(request, search="", limit=None):
    params = {"buscar": search} if search else {}
    if limit:
        params["limite"] = limit
    return with_dates(
        call("ms-usuarios", "GET", "/api/usuarios/trabajadores/", request=request, params=params)
    )


def worker(request, pk):
    return with_dates(
        call("ms-usuarios", "GET", f"/api/usuarios/trabajadores/{pk}/", request=request)
    )


def create_worker(request, payload):
    return call("ms-usuarios", "POST", "/api/usuarios/trabajadores/", request=request, json=payload)


def update_worker(request, pk, payload):
    return call(
        "ms-usuarios", "PATCH", f"/api/usuarios/trabajadores/{pk}/", request=request, json=payload
    )


def toggle_worker(request, pk):
    return call(
        "ms-usuarios", "POST", f"/api/usuarios/trabajadores/{pk}/estado/", request=request, json={}
    )


def reset_password(request, pk):
    return call(
        "ms-usuarios",
        "POST",
        f"/api/usuarios/trabajadores/{pk}/contrasena/",
        request=request,
        json={},
    )


def activity(request, user_id=None, limit=200):
    params = {"limite": limit}
    if user_id:
        params["usuario"] = user_id
    return with_dates(
        call("ms-usuarios", "GET", "/api/usuarios/actividad/", request=request, params=params)
    )


# ---------------------------------------------------------------- ms-zonas


def zones(request):
    return call("ms-zonas", "GET", "/api/zonas/zonas/", request=request)


def calendar(request):
    return with_dates(call("ms-zonas", "GET", "/api/zonas/calendario/", request=request))


def history(request):
    return with_dates(call("ms-zonas", "GET", "/api/zonas/historial/", request=request))


# ---------------------------------------------------------------- ms-pronosticos


def forecast_summary(request):
    return call("ms-pronosticos", "GET", "/api/pronosticos/resumen/", request=request)


def forecasts(request, *, scope=None, user_id=None):
    params = {}
    if scope:
        params["alcance"] = scope
    if user_id:
        params["usuario"] = user_id
    return with_dates(
        call("ms-pronosticos", "GET", "/api/pronosticos/registros/", request=request, params=params)
    )


# ---------------------------------------------------------------- ms-usuarios (WhatsApp propio)


def update_my_whatsapp(request, number):
    return call(
        "ms-usuarios", "PATCH", "/api/usuarios/auth/me/", request=request, json={"whatsapp": number}
    )


# ---------------------------------------------------------------- ms-notificaciones


def report_preview(request):
    return call(
        "ms-notificaciones",
        "GET",
        "/api/notificaciones/reporte-diario/vista-previa/",
        request=request,
    )


def send_zone_of_the_day(request, payload):
    return with_dates(
        call(
            "ms-notificaciones",
            "POST",
            "/api/notificaciones/zona-del-dia/",
            request=request,
            json=payload,
        )
    )


def messages(request, user_id=None, scope=None):
    params = {}
    if user_id:
        params["usuario"] = user_id
    if scope:
        params["alcance"] = scope
    return with_dates(
        call(
            "ms-notificaciones",
            "GET",
            "/api/notificaciones/mensajes/",
            request=request,
            params=params,
        )
    )


def set_worker_whatsapp(request, pk, number):
    return call(
        "ms-usuarios",
        "PATCH",
        f"/api/usuarios/trabajadores/{pk}/whatsapp/",
        request=request,
        json={"whatsapp": number},
    )


def send_direct_message(request, worker_id, text):
    return call(
        "ms-notificaciones",
        "POST",
        "/api/notificaciones/mensaje-directo/",
        request=request,
        json={"trabajador": worker_id, "texto": text},
    )


def notifications_summary(request):
    return call("ms-notificaciones", "GET", "/api/notificaciones/resumen/", request=request)


def whatsapp_status(request):
    return call("ms-notificaciones", "GET", "/api/notificaciones/whatsapp/estado/", request=request)


def whatsapp_start(request):
    return call(
        "ms-notificaciones",
        "POST",
        "/api/notificaciones/whatsapp/iniciar/",
        request=request,
        json={},
    )


def whatsapp_logout(request):
    return call(
        "ms-notificaciones",
        "POST",
        "/api/notificaciones/whatsapp/cerrar/",
        request=request,
        json={},
    )


def whatsapp_qr(request):
    return call(
        "ms-notificaciones", "GET", "/api/notificaciones/whatsapp/qr/", request=request, raw=True
    )
