"""Control de sesión del portal.

La sesión guarda el token JWT.  En cada página protegida se consulta a
ms-usuarios (``/auth/me/``) para confirmar que la cuenta sigue activa y
tener los datos actualizados (por ejemplo, si el jefe cambió su región).
"""

from functools import wraps
from urllib.parse import urlencode

from django.http import HttpResponseForbidden, JsonResponse
from django.shortcuts import redirect, render, resolve_url

from . import api


def start_session(request, login_data):
    request.session.cycle_key()
    request.session["token"] = login_data["token"]
    request.session["usuario"] = login_data["usuario"]


def end_session(request):
    request.session.flush()


def _deny_anonymous(request, json_response):
    if json_response:
        return JsonResponse({"detalle": "Tu sesión expiró. Vuelve a iniciar sesión."}, status=401)
    login_url = resolve_url("accounts:access")
    return redirect(f"{login_url}?{urlencode({'next': request.get_full_path()})}")


def _token_is_outdated(previous, current):
    """El token lleva rol y región: si cambiaron, hay que pedir uno nuevo."""
    if not previous:
        return False
    return previous.get("rol") != current.get("rol") or previous.get("zona") != current.get("zona")


def _expected_user(request):
    """Cuenta con la que la pestaña cargó la página (la manda el navegador)."""
    expected = request.headers.get("X-H2O-Usuario", "")
    if not expected and request.method == "POST":
        expected = request.POST.get("_h2o_usuario", "")
    return expected.strip()


def _account_changed(request, user, json_response):
    """La pestaña era de otra cuenta: no se hace nada con la sesión actual."""
    current = user.get("nombre_completo") or user.get("email") or "otra cuenta"
    message = (
        f"En otra pestaña se entró como {current}. No se envió nada para no usar "
        "la cuenta equivocada. Vuelve a cargar la página o abre la otra cuenta en "
        "otra dirección (localhost / 127.0.0.1)."
    )
    if json_response or request.headers.get("X-H2O-Usuario"):
        return JsonResponse({"detalle": message, "cambio_de_cuenta": True}, status=409)
    return render(
        request,
        "errors/session_changed.html",
        {"message": message, "current": user},
        status=409,
    )


def login_required(view=None, *, boss=False, json_response=False):
    def decorator(view_func):
        @wraps(view_func)
        def wrapper(request, *args, **kwargs):
            if not request.session.get("token"):
                return _deny_anonymous(request, json_response)
            try:
                user = api.me(request)
                if _token_is_outdated(request.session.get("usuario"), user):
                    request.session["token"] = api.refresh_token(request)["token"]
            except api.Unauthorized:
                end_session(request)
                return _deny_anonymous(request, json_response)
            except api.ServiceUnavailable:
                # Si ms-usuarios no responde se usan los últimos datos conocidos.
                user = request.session.get("usuario")
            request.session["usuario"] = user
            request.h2o_user = user
            expected = _expected_user(request)
            if expected and expected != str(user.get("id")):
                return _account_changed(request, user, json_response)
            if boss and user.get("rol") != "jefe":
                if json_response:
                    return JsonResponse({"detalle": "Función exclusiva del jefe."}, status=403)
                return HttpResponseForbidden(
                    "Este panel es exclusivo para usuarios con rol de jefe."
                )
            return view_func(request, *args, **kwargs)

        return wrapper

    if view is not None:
        return decorator(view)
    return decorator


def boss_required(view):
    return login_required(view, boss=True)
