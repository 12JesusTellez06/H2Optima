import json
from datetime import timedelta

from django.http import HttpResponse, JsonResponse
from django.shortcuts import redirect, render
from django.urls import get_script_prefix, reverse, set_script_prefix
from django.utils import timezone
from django.utils.formats import date_format
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_GET, require_POST

from . import api
from .auth import boss_required, end_session, login_required, start_session
from .forms import (
    DirectMessageForm,
    LoginForm,
    MyWhatsAppForm,
    WorkerEditForm,
    WorkerForm,
    ZoneOfTheDayForm,
)
from .slots import (
    open_accounts,
    per_window,
    save_session_in_slot,
    slot_for_login,
    slot_of,
    slot_prefix,
)

# ---------------------------------------------------------------- acceso


def home(request):
    user = request.session.get("usuario")
    if not request.session.get("token") or not user:
        return redirect("accounts:access")
    return redirect(
        "accounts:boss_dashboard" if user.get("rol") == "jefe" else "dashboard:forecast"
    )


def _login_in_other_slot(request, slot, data):
    """Inicia la sesión en /c/N/ sin tocar la sesión de esta pestaña."""
    previous = get_script_prefix()
    set_script_prefix(slot_prefix(request, slot) + "/")
    try:
        target = reverse(
            "accounts:boss_dashboard" if data["destino"] == "jefatura" else "dashboard:forecast"
        )
    finally:
        set_script_prefix(previous)
    response = redirect(target)
    return save_session_in_slot(
        request, response, slot, {"token": data["token"], "usuario": data["usuario"]}
    )


def access(request):
    another = request.GET.get("otra") == "1"
    if request.method == "GET" and request.session.get("token") and not another:
        return home(request)

    active_panel = "worker"
    worker_form = LoginForm(prefix="worker")
    boss_form = LoginForm(prefix="boss")

    if request.method == "POST":
        is_boss = request.POST.get("action") == "boss_login"
        active_panel = "boss" if is_boss else "worker"
        form = LoginForm(request.POST, prefix=active_panel)
        if form.is_valid():
            try:
                data = api.login(
                    request,
                    form.cleaned_data["username"],
                    form.cleaned_data["password"],
                    "jefe" if is_boss else "trabajador",
                )
            except api.ApiError as error:
                form.add_error(None, error.message)
            else:
                slot = slot_of(request)
                if per_window() or request.session.get("token"):
                    slot = slot_for_login(request, data["usuario"])
                if slot is None:
                    form.add_error(
                        None,
                        "Ya hay 9 cuentas abiertas en este navegador. Cierra alguna con "
                        "«Salir» y vuelve a intentar.",
                    )
                elif slot != slot_of(request):
                    return _login_in_other_slot(request, slot, data)
                else:
                    start_session(request, data)
                    next_url = request.GET.get("next", "")
                    if next_url and url_has_allowed_host_and_scheme(
                        next_url, allowed_hosts={request.get_host()}
                    ):
                        return redirect(next_url)
                    return redirect(
                        "accounts:boss_dashboard"
                        if data["destino"] == "jefatura"
                        else "dashboard:forecast"
                    )
        if is_boss:
            boss_form = form
        else:
            worker_form = form

    return render(
        request,
        "accounts/access.html",
        {
            "active_panel": active_panel,
            "worker_login_form": worker_form,
            "boss_login_form": boss_form,
            "open_accounts": open_accounts(request),
        },
    )


@require_GET
def session_status(request):
    """Quién está en la sesión de ESTE navegador (sin llamar a otros servicios).

    Lo usa cada pestaña para darse cuenta si en otra pestaña se entró con
    una cuenta distinta y avisar en vez de cambiar de usuario en silencio.
    """
    user = request.session.get("usuario") if request.session.get("token") else None
    if not user:
        return JsonResponse({"id": None})
    return JsonResponse(
        {
            "id": user.get("id"),
            "nombre": user.get("nombre_completo") or user.get("email"),
            "rol": user.get("rol"),
        }
    )


@require_POST
def logout(request):
    if request.session.get("token"):
        try:
            api.logout(request)
        except (api.ApiError, api.ServiceUnavailable):
            pass
    end_session(request)
    return redirect("accounts:access")


# ---------------------------------------------------------------- operación


def _zones_for(request):
    zones = api.zones(request)
    user = request.h2o_user
    if user.get("rol") != "jefe":
        assigned = (user.get("zona") or {}).get("codigo")
        zones = [zone for zone in zones if zone["codigo"] == assigned]
    return zones


@login_required
def forecast(request):
    calendar = api.calendar(request)
    api.record_view(request, "Pronóstico", "Consultó el módulo de pronóstico.")
    return render(
        request,
        "dashboard/index.html",
        {
            "zones": _zones_for(request),
            "min_prediction_date": calendar["fecha_minima"],
            "max_prediction_date": calendar["fecha_maxima"],
        },
    )


@login_required
def methodology(request):
    history = api.history(request)
    api.record_view(request, "Metodología", "Consultó metodología e historial operativo.")
    return render(
        request,
        "dashboard/methodology.html",
        {
            "daily_history": history["dias"],
            "active_zone_count": history["zonas_activas"],
            "min_prediction_date": history["fecha_minima"],
        },
    )


REPORT_FILTERS = {
    "recibidos": ("reporte_diario",),
    "enviados": ("zona_del_dia", "mensaje_directo"),
}
# Para el trabajador es al revés: él envía reportes y recibe avisos.
WORKER_FILTERS = {
    "enviados": ("reporte_diario",),
    "recibidos": ("zona_del_dia", "mensaje_directo"),
}


def _local_day(message):
    created = message.get("creado")
    if not created:
        return None
    return timezone.localtime(created).date() if hasattr(created, "hour") else created


def _day_groups(messages):
    """Agrupa el historial por día («Hoy», «Ayer», «martes 8 de diciembre»)."""
    today = timezone.localdate()
    groups = []
    for message in messages:
        day = _local_day(message)
        if not groups or groups[-1]["day"] != day:
            if day == today:
                label = "Hoy"
            elif day == today - timedelta(days=1):
                label = "Ayer"
            elif day:
                label = date_format(day, r"l j \d\e F")
            else:
                label = "Sin fecha"
            groups.append({"day": day, "label": label, "items": []})
        groups[-1]["items"].append(message)
    return groups


def _filtered(messages, filters, view):
    if view in filters:
        return [message for message in messages if message["tipo"] in filters[view]]
    return messages


def _counts(messages, filters):
    return {
        "todos": len(messages),
        **{
            name: sum(1 for message in messages if message["tipo"] in kinds)
            for name, kinds in filters.items()
        },
    }


def _report_today(messages, user_id):
    today = timezone.localdate()
    return next(
        (
            message
            for message in messages
            if message["tipo"] == "reporte_diario"
            and message["remitente"]["id"] == user_id
            and message["estado"] != "fallido"
            and _local_day(message) == today
        ),
        None,
    )


def _team_board(request, workers, messages):
    """Una tarjeta por trabajador con su reporte de hoy y su último mensaje."""
    board = []
    for worker in workers:
        own = [
            message
            for message in messages
            if worker["id"] in (message["remitente"]["id"], message["destinatario"]["id"])
        ]
        board.append(
            {
                **worker,
                "reporte_hoy": _report_today(own, worker["id"]),
                "ultimo_mensaje": own[0] if own else None,
                "mensajes_total": len(own),
            }
        )
    return board


def _boss_report(request):
    """Pestaña «Reporte» del jefe dentro del panel de operador (sin ir a Jefatura)."""
    zones = api.zones(request)
    notice = None
    if request.method == "POST":
        action = request.POST.get("action")
        worker_id = request.POST.get("trabajador", "")
        try:
            if action in ("send_message", "send_zone"):
                worker = _get_worker(request, int(worker_id)) if worker_id.isdigit() else None
                if worker is None:
                    notice = {"ok": False, "text": "Selecciona un trabajador válido."}
                elif action == "send_message":
                    form = DirectMessageForm(request.POST)
                    if form.is_valid():
                        notice, _ = _send_direct_message(request, worker, form)
                    else:
                        notice = {
                            "ok": False,
                            "text": " ".join(
                                error for errors in form.errors.values() for error in errors
                            ),
                        }
                else:
                    form = _zone_form(worker, zones, request.POST)
                    if form.is_valid():
                        notice = _send_zone_of_the_day(request, worker, form)
                    else:
                        notice = {"ok": False, "text": "Revisa la zona y el día."}
                if notice is not None:
                    notice["worker_id"] = worker["id"] if worker else None
            elif action == "start_session":
                api.whatsapp_start(request)
                notice = {"ok": True, "text": "Escanea el código QR con el celular de jefatura."}
        except api.ApiError as error:
            notice = {"ok": False, "text": error.message}
        except api.ServiceUnavailable as error:
            notice = {"ok": False, "text": str(error)}

    api.record_view(request, "Reporte", "Consultó los reportes de sus trabajadores.")
    messages = _optional(api.messages, request) or []
    workers = api.workers(request)
    board = _team_board(request, workers, messages)
    view = request.GET.get("ver", "todos")
    shown = _filtered(messages, REPORT_FILTERS, view)
    reported = sum(1 for worker in board if worker["reporte_hoy"])
    return render(
        request,
        "dashboard/report.html",
        {
            "boss_mode": True,
            "notice": notice,
            "status": _optional(
                api.whatsapp_status, request, default={"estado": "SERVICIO_APAGADO"}
            ),
            "team": board,
            "reported_count": reported,
            "pending_count": len(board) - reported,
            "progress": round(100 * reported / len(board)) if board else 0,
            "zones": zones,
            "today": timezone.localdate(),
            "view": view,
            "groups": _day_groups(shown[:60]),
            "counts": _counts(messages, REPORT_FILTERS),
        },
    )


@login_required
def report(request):
    """Pestaña «Reporte» del panel de operador.

    Trabajador: manda su reporte de hoy por WhatsApp y ve sus mensajes.
    Jefe: ve el reporte de cada trabajador y le escribe sin salir de esta pestaña.
    """
    if request.h2o_user.get("rol") == "jefe":
        return _boss_report(request)
    api.record_view(request, "Reporte", "Abrió la página para mandar su reporte de hoy.")
    user = request.h2o_user
    messages = _optional(api.messages, request) or []
    view = request.GET.get("ver", "todos")
    zone_notice = next(
        (
            message
            for message in messages
            if message["tipo"] == "zona_del_dia" and message["destinatario"]["id"] == user.get("id")
        ),
        None,
    )
    return render(
        request,
        "dashboard/report.html",
        {
            "report_today": _report_today(messages, user.get("id")),
            "zone_notice": zone_notice,
            "view": view,
            "groups": _day_groups(_filtered(messages, WORKER_FILTERS, view)[:40]),
            "counts": _counts(messages, WORKER_FILTERS),
        },
    )


@boss_required
def operator_whatsapp_qr(request):
    return boss_whatsapp_qr(request)


# ---------------------------------------------------------------- jefatura


def _boss_context(*, active_section, page_title, page_eyebrow="Centro de supervisión"):
    return {
        "active_section": active_section,
        "page_title": page_title,
        "page_eyebrow": page_eyebrow,
    }


def _with_forecast_counts(request, workers):
    counts = api.forecast_summary(request)["por_usuario"]
    for worker in workers:
        worker["pronosticos_total"] = counts.get(str(worker["id"]), 0)
    return workers


def _optional(function, *args, default=None, **kwargs):
    """Las funciones de WhatsApp son secundarias: si ms-notificaciones falla, la página sigue."""
    try:
        return function(*args, **kwargs)
    except (api.ServiceUnavailable, api.ApiError):
        return default


def _with_report_flags(request, workers):
    summary = _optional(api.notifications_summary, request, default={}) or {}
    reported = set(summary.get("trabajadores_con_reporte_hoy", []))
    for worker in workers:
        worker["reporte_hoy"] = worker["id"] in reported
    return workers


def _get_worker(request, pk):
    try:
        worker = api.worker(request, pk)
    except api.ApiError as error:
        if error.status_code == 404:
            return None
        raise
    return _with_forecast_counts(request, [worker])[0]


@boss_required
def boss_dashboard(request):
    summary = api.users_summary(request)
    forecasts = api.forecast_summary(request)
    context = _boss_context(active_section="summary", page_title="Panel de jefatura")
    context.update(
        {
            "worker_count": summary["trabajadores"],
            "active_count": summary["activos"],
            "today_activity_count": summary["actividad_hoy"],
            "today_forecast_count": forecasts["hoy"],
            "recent_workers": _with_forecast_counts(request, api.workers(request, limit=5)),
            "recent_activities": api.activity(request, limit=8),
        }
    )
    return render(request, "accounts/boss_dashboard.html", context)


@boss_required
def boss_workers(request):
    search = request.GET.get("buscar", "").strip()
    context = _boss_context(active_section="workers", page_title="Personal")
    context.update(
        {
            "workers": _with_report_flags(
                request, _with_forecast_counts(request, api.workers(request, search=search))
            ),
            "search": search,
        }
    )
    return render(request, "accounts/boss_workers.html", context)


@boss_required
def boss_worker_create(request):
    zones = api.zones(request)
    credentials = None
    form = WorkerForm(zones=zones)
    if request.method == "POST":
        form = WorkerForm(request.POST, zones=zones)
        if form.is_valid():
            try:
                result = api.create_worker(request, form.to_api())
            except api.ApiError as error:
                form.add_api_errors(error.data)
            else:
                credentials = result["credenciales"]
                form = WorkerForm(zones=zones)
    context = _boss_context(active_section="create", page_title="Nueva cuenta")
    context.update({"registration_form": form, "credentials": credentials})
    return render(request, "accounts/boss_worker_form.html", context)


def _zone_form(worker, zones, data=None):
    initial = {
        "zone": (worker.get("zona") or {}).get("codigo", ""),
        "day": timezone.localdate(),
        "update_region": True,
    }
    return ZoneOfTheDayForm(data, initial=initial, zones=zones)


def _send_zone_of_the_day(request, worker, form):
    """Avisa por WhatsApp la zona del día y, si se pidió, la asigna como región."""
    data = form.cleaned_data
    if data["update_region"] and data["zone"] != (worker.get("zona") or {}).get("codigo"):
        api.update_worker(
            request,
            worker["id"],
            {
                "nombres": worker["nombres"],
                "apellido_paterno": worker["apellido_paterno"],
                "apellido_materno": worker["apellido_materno"],
                "zona": data["zone"],
            },
        )
    try:
        result = api.send_zone_of_the_day(
            request,
            {
                "trabajador": worker["id"],
                "zona": data["zone"],
                "fecha": data["day"].isoformat(),
                "nota": data["note"],
            },
        )
    except api.ApiError as error:
        return {"ok": False, "text": error.message, "message": error.data.get("mensaje")}
    message = result["mensaje"]
    label = (
        "enviado por WhatsApp" if message["estado"] == "enviado" else "guardado en modo simulado"
    )
    return {
        "ok": True,
        "text": f"Mensaje {label} a {worker['nombre_completo']}.",
        "message": message,
    }


def _digits(value):
    return "".join(character for character in (value or "") if character.isdigit())


def _send_direct_message(request, worker, form):
    """Guarda el número si cambió y envía el mensaje libre."""
    number = form.cleaned_data["whatsapp"]
    current = worker.get("whatsapp", "")
    if _digits(number) and not current.endswith(_digits(number)[-10:]):
        try:
            worker = api.set_worker_whatsapp(request, worker["id"], number)
        except api.ApiError as error:
            return {"ok": False, "text": error.message}, worker
    try:
        result = api.send_direct_message(request, worker["id"], form.cleaned_data["text"])
    except api.ApiError as error:
        return {"ok": False, "text": error.message}, worker
    message = result["mensaje"]
    label = (
        "enviado por WhatsApp" if message["estado"] == "enviado" else "guardado en modo simulado"
    )
    return {
        "ok": True,
        "text": f"Mensaje {label} a +{message['destinatario']['whatsapp']}.",
    }, worker


@boss_required
def boss_worker_detail(request, pk):
    worker = _get_worker(request, pk)
    if worker is None:
        return render(
            request,
            "errors/service_unavailable.html",
            {"message": "El trabajador solicitado no existe.", "service": "ms-usuarios"},
            status=404,
        )
    zones = api.zones(request)
    credentials = None
    notice = None
    message_notice = None
    form = WorkerEditForm(initial=WorkerEditForm.initial_from(worker), zones=zones)
    zone_form = _zone_form(worker, zones)
    message_form = DirectMessageForm(initial={"whatsapp": worker.get("whatsapp", "")})

    if request.method == "POST":
        action = request.POST.get("action")
        if action == "update_worker":
            form = WorkerEditForm(request.POST, zones=zones)
            if form.is_valid():
                try:
                    api.update_worker(request, pk, form.to_api())
                except api.ApiError as error:
                    form.add_api_errors(error.data)
                else:
                    worker = _get_worker(request, pk)
                    form = WorkerEditForm(initial=WorkerEditForm.initial_from(worker), zones=zones)
                    zone_form = _zone_form(worker, zones)
        elif action == "toggle_worker":
            api.toggle_worker(request, pk)
            worker = _get_worker(request, pk)
        elif action == "reset_password":
            credentials = api.reset_password(request, pk)
        elif action == "send_message":
            message_form = DirectMessageForm(request.POST)
            if message_form.is_valid():
                try:
                    message_notice, worker = _send_direct_message(request, worker, message_form)
                except api.ServiceUnavailable as error:
                    message_notice = {"ok": False, "text": str(error)}
                worker = _get_worker(request, pk)
                form = WorkerEditForm(initial=WorkerEditForm.initial_from(worker), zones=zones)
                if message_notice["ok"]:
                    message_form = DirectMessageForm(
                        initial={"whatsapp": worker.get("whatsapp", "")}
                    )
        elif action == "send_zone":
            zone_form = _zone_form(worker, zones, request.POST)
            if zone_form.is_valid():
                try:
                    notice = _send_zone_of_the_day(request, worker, zone_form)
                except api.ServiceUnavailable as error:
                    notice = {"ok": False, "text": str(error)}
                worker = _get_worker(request, pk)
                form = WorkerEditForm(initial=WorkerEditForm.initial_from(worker), zones=zones)
                if notice["ok"]:
                    zone_form = _zone_form(worker, zones)

    worker_messages = (_optional(api.messages, request, user_id=pk) or [])[:8]
    context = _boss_context(active_section="workers", page_title="Detalle del trabajador")
    context.update(
        {
            "worker": worker,
            "worker_form": form,
            "zone_form": zone_form,
            "notice": notice,
            "message_form": message_form,
            "message_notice": message_notice,
            "credentials": credentials,
            "recent_activities": api.activity(request, user_id=pk, limit=10),
            "worker_messages": worker_messages,
            "worker_groups": _day_groups(worker_messages),
        }
    )
    return render(request, "accounts/boss_worker_detail.html", context)


@boss_required
def boss_whatsapp(request):
    notice = None
    saved = request.h2o_user.get("whatsapp", "") or ""
    # En pantalla ya aparece «+52»: se muestran solo los 10 dígitos.
    local = saved[2:] if len(saved) == 12 and saved.startswith("52") else saved
    number_form = MyWhatsAppForm(initial={"whatsapp": local})
    if request.method == "POST":
        action = request.POST.get("action")
        try:
            if action == "start_session":
                api.whatsapp_start(request)
                notice = {
                    "ok": True,
                    "text": "Sesión iniciada. Escanea el código QR con tu celular.",
                }
            elif action == "logout_session":
                api.whatsapp_logout(request)
                notice = {"ok": True, "text": "WhatsApp desvinculado."}
            elif action == "save_number":
                number_form = MyWhatsAppForm(request.POST)
                if number_form.is_valid():
                    user = api.update_my_whatsapp(request, number_form.cleaned_data["whatsapp"])
                    request.session["usuario"] = user
                    request.h2o_user = user
                    notice = {"ok": True, "text": "Tu número quedó guardado para recibir reportes."}
        except api.ApiError as error:
            notice = {"ok": False, "text": error.message}
        except api.ServiceUnavailable as error:
            notice = {"ok": False, "text": str(error)}

    status = _optional(api.whatsapp_status, request, default={"estado": "SERVICIO_APAGADO"})
    workers = api.workers(request)
    summary = _optional(api.notifications_summary, request, default={}) or {}
    messages = _optional(api.messages, request) or []
    board = _team_board(request, workers, messages)
    reported = sum(1 for worker in board if worker["reporte_hoy"])
    view = request.GET.get("ver", "todos")
    context = _boss_context(
        active_section="whatsapp", page_title="WhatsApp", page_eyebrow="Mensajes con WAHA"
    )
    context.update(
        {
            "status": status,
            "notice": notice,
            "number_form": number_form,
            "summary": summary,
            "report_board": board,
            "reported_count": reported,
            "progress": round(100 * reported / len(board)) if board else 0,
            "view": view,
            "groups": _day_groups(_filtered(messages, REPORT_FILTERS, view)[:100]),
            "counts": _counts(messages, REPORT_FILTERS),
        }
    )
    return render(request, "accounts/boss_whatsapp.html", context)


@boss_required
def boss_whatsapp_qr(request):
    try:
        image = api.whatsapp_qr(request)
    except (api.ApiError, api.ServiceUnavailable):
        return HttpResponse("QR no disponible", status=404, content_type="text/plain")
    response = HttpResponse(image, content_type="image/png")
    response["Cache-Control"] = "no-store"
    return response


@boss_required
def boss_activity(request):
    context = _boss_context(active_section="activity", page_title="Actividad")
    context["activities"] = api.activity(request, limit=200)
    return render(request, "accounts/boss_activity.html", context)


@boss_required
def boss_forecasts_today(request):
    context = _boss_context(
        active_section="forecasts",
        page_title="Pronósticos de hoy",
        page_eyebrow="Supervisión de resultados",
    )
    context.update(
        {
            "forecasts": api.forecasts(request, scope="hoy"),
            "forecast_scope": "today",
            "forecast_date": timezone.localdate(),
        }
    )
    return render(request, "accounts/boss_forecasts.html", context)


@boss_required
def boss_worker_forecasts(request, pk):
    worker = _get_worker(request, pk)
    if worker is None:
        return redirect("accounts:boss_workers")
    context = _boss_context(
        active_section="workers",
        page_title=f"Pronósticos de {worker['nombre_completo']}",
        page_eyebrow="Historial individual",
    )
    context.update(
        {
            "forecasts": api.forecasts(request, user_id=pk),
            "forecast_scope": "worker",
            "worker": worker,
        }
    )
    return render(request, "accounts/boss_forecasts.html", context)


# ---------------------------------------------------------------- API del navegador
# El JavaScript del navegador llama aquí; el portal reenvía la petición a
# ms-pronosticos con el token de la sesión (el token nunca llega al navegador).


def _relay(method, path, request, payload=None, service="ms-pronosticos", params=None):
    try:
        data = api.call(service, method, path, request=request, json=payload, params=params)
        return JsonResponse(data, status=200, safe=False)
    except api.ApiError as error:
        return JsonResponse(error.data, status=error.status_code)


@require_GET
@login_required(json_response=True)
def portal_model_status(request):
    return _relay("GET", "/api/pronosticos/modelo/", request)


@require_POST
@login_required(json_response=True)
def portal_forecast(request):
    try:
        payload = json.loads(request.body or b"{}")
    except json.JSONDecodeError:
        return JsonResponse({"detalle": "El cuerpo debe ser JSON válido."}, status=400)
    return _relay("POST", "/api/pronosticos/demanda/", request, payload)


@require_GET
@login_required(json_response=True)
def portal_report_preview(request):
    folio = request.GET.get("folio", "")
    return _relay(
        "GET",
        "/api/notificaciones/reporte-diario/vista-previa/",
        request,
        service="ms-notificaciones",
        params={"folio": folio} if folio.isdigit() else None,
    )


@require_POST
@login_required(json_response=True)
def portal_report_send(request):
    try:
        payload = json.loads(request.body or b"{}")
    except json.JSONDecodeError:
        return JsonResponse({"detalle": "El cuerpo debe ser JSON válido."}, status=400)
    return _relay(
        "POST", "/api/notificaciones/reporte-diario/", request, payload, service="ms-notificaciones"
    )
