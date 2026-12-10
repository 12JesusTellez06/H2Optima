"""Varias cuentas abiertas a la vez en el mismo navegador.

El navegador guarda una sola cookie de sesión por dirección, así que antes
jefe y operador no podían estar abiertos al mismo tiempo en la misma página
(por ejemplo h2optima-jiquilpan.onrender.com).  Ahora cada cuenta extra vive
en su propio "lugar":

    /                 -> lugar 0, cookie "sessionid"
    /c/1/...          -> lugar 1, cookie "sessionid_1"
    /c/2/...          -> lugar 2, cookie "sessionid_2"   (hasta 9)

AccountSlotMiddleware quita el prefijo /c/N antes de buscar la vista y lo
pone como prefijo de las URLs ({% url %}, redirect), de modo que todas las
ligas de esa pestaña se quedan en su lugar.  SlotSessionMiddleware lee y
escribe la cookie de sesión del lugar que corresponde.
"""

import re
import time
from importlib import import_module

from django.conf import settings
from django.contrib.sessions.backends.base import UpdateError
from django.contrib.sessions.exceptions import SessionInterrupted
from django.http import HttpResponseRedirect
from django.urls import get_script_prefix, set_script_prefix
from django.utils.cache import patch_vary_headers
from django.utils.http import http_date

MAX_SLOT = 9
SLOT_RE = re.compile(r"^/c/([1-9])(/.*)?$")


def cookie_name(slot):
    base = settings.SESSION_COOKIE_NAME
    return f"{base}_{slot}" if slot else base


def slot_of(request):
    return getattr(request, "h2o_slot", 0)


class AccountSlotMiddleware:
    """Detecta /c/N/ y hace que Django vea la ruta sin ese prefijo."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        match = SLOT_RE.match(request.path_info)
        if not match:
            request.h2o_slot = 0
            request.h2o_base = ""
            return self.get_response(request)

        slot = int(match.group(1))
        if match.group(2) is None:  # /c/2 -> /c/2/
            return HttpResponseRedirect(request.path + "/")

        rest = match.group(2)
        base = request.META.get("SCRIPT_NAME", "").rstrip("/") + f"/c/{slot}"
        request.h2o_slot = slot
        request.h2o_base = base
        request.META["SCRIPT_NAME"] = base
        request.META["PATH_INFO"] = rest
        request.path_info = rest
        request.path = base + rest

        previous = get_script_prefix()
        set_script_prefix(base + "/")
        try:
            return self.get_response(request)
        finally:
            set_script_prefix(previous)


class SlotSessionMiddleware:
    """Igual que SessionMiddleware de Django, pero con una cookie por lugar."""

    def __init__(self, get_response):
        self.get_response = get_response
        engine = import_module(settings.SESSION_ENGINE)
        self.SessionStore = engine.SessionStore

    def __call__(self, request):
        name = cookie_name(slot_of(request))
        request.session = self.SessionStore(request.COOKIES.get(name))
        response = self.get_response(request)
        return self._save(request, response, name)

    def _save(self, request, response, name):
        try:
            accessed = request.session.accessed
            modified = request.session.modified
            empty = request.session.is_empty()
        except AttributeError:
            return response

        if name in request.COOKIES and empty:
            response.delete_cookie(
                name,
                path=settings.SESSION_COOKIE_PATH,
                domain=settings.SESSION_COOKIE_DOMAIN,
                samesite=settings.SESSION_COOKIE_SAMESITE,
            )
            need_vary_cookie = True
        else:
            need_vary_cookie = accessed
            if (modified or settings.SESSION_SAVE_EVERY_REQUEST) and not empty:
                if request.session.get_expire_at_browser_close():
                    max_age = None
                    expires = None
                else:
                    max_age = request.session.get_expiry_age()
                    expires = http_date(time.time() + max_age)
                if response.status_code < 500:
                    try:
                        request.session.save()
                    except UpdateError as error:
                        raise SessionInterrupted(
                            "La sesión se cerró mientras se atendía la petición."
                        ) from error
                    response.set_cookie(
                        name,
                        request.session.session_key,
                        max_age=max_age,
                        expires=expires,
                        domain=settings.SESSION_COOKIE_DOMAIN,
                        path=settings.SESSION_COOKIE_PATH,
                        secure=settings.SESSION_COOKIE_SECURE or None,
                        httponly=settings.SESSION_COOKIE_HTTPONLY or None,
                        samesite=settings.SESSION_COOKIE_SAMESITE,
                    )
                    need_vary_cookie = True
        if need_vary_cookie:
            patch_vary_headers(response, ("Cookie",))
        return response


def _slot_in_use(request, slot):
    value = request.COOKIES.get(cookie_name(slot))
    if not value:
        return False
    engine = import_module(settings.SESSION_ENGINE)
    try:
        return bool(engine.SessionStore(value).get("token"))
    except Exception:  # cookie vieja o alterada: el lugar está libre
        return False


def other_account_url(request):
    """Liga de acceso en el primer lugar libre (para abrir otra cuenta)."""
    current = slot_of(request)
    for slot in range(0, MAX_SLOT + 1):
        if slot != current and not _slot_in_use(request, slot):
            prefix = f"/c/{slot}" if slot else ""
            outer = request.META.get("SCRIPT_NAME", "")
            if current:
                outer = outer[: -len(f"/c/{current}")]
            return f"{outer.rstrip('/')}{prefix}/cuenta/acceso/"
    return ""
