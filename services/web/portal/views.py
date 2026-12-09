import json

from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_GET, require_POST

from . import api
from .auth import boss_required, end_session, login_required, start_session
from .forms import LoginForm, WorkerEditForm, WorkerForm

# ---------------------------------------------------------------- acceso


def home(request):
    user = request.session.get("usuario")
    if not request.session.get("token") or not user:
        return redirect("accounts:access")
    return redirect(
        "accounts:boss_dashboard" if user.get("rol") == "jefe" else "dashboard:forecast"
    )


def access(request):
    if request.method == "GET" and request.session.get("token"):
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
        },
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
            "workers": _with_forecast_counts(request, api.workers(request, search=search)),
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
    form = WorkerEditForm(initial=WorkerEditForm.initial_from(worker), zones=zones)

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
        elif action == "toggle_worker":
            api.toggle_worker(request, pk)
            worker = _get_worker(request, pk)
        elif action == "reset_password":
            credentials = api.reset_password(request, pk)

    context = _boss_context(active_section="workers", page_title="Detalle del trabajador")
    context.update(
        {
            "worker": worker,
            "worker_form": form,
            "credentials": credentials,
            "recent_activities": api.activity(request, user_id=pk, limit=10),
        }
    )
    return render(request, "accounts/boss_worker_detail.html", context)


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


def _relay(method, path, request, payload=None):
    try:
        data = api.call("ms-pronosticos", method, path, request=request, json=payload)
        return JsonResponse(data, status=200)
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
