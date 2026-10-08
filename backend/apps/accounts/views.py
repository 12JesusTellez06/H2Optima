from django.contrib.auth import get_user_model, login, logout
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.contrib.auth.views import redirect_to_login
from django.db.models import Count, Max, Q
from django.http import HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views import View

from apps.forecasting.models import DemandForecast

from .activity import log_activity
from .forms import (
    InstitutionalAuthenticationForm,
    InstitutionalRegistrationForm,
    WorkerEditForm,
)
from .models import ActivityLog
from .services import generate_initial_password


class AccessView(View):
    template_name = "accounts/access.html"

    def get(self, request):
        if request.user.is_authenticated:
            destination = (
                "accounts:boss_dashboard"
                if request.user.is_staff
                else "dashboard:forecast"
            )
            return redirect(destination)
        return self._render(request)

    def post(self, request):
        action = request.POST.get("action", "worker_login")
        is_boss_login = action == "boss_login"
        prefix = "boss" if is_boss_login else "worker"
        form = InstitutionalAuthenticationForm(request, data=request.POST, prefix=prefix)

        if form.is_valid():
            user = form.get_user()
            if is_boss_login and not user.is_staff:
                form.add_error(
                    None,
                    "Esta cuenta pertenece a un trabajador. Usa el acceso de Trabajador.",
                )
                log_activity(
                    request,
                    user=user,
                    action=ActivityLog.Action.LOGIN,
                    module="Acceso",
                    description="Intento de acceso al panel de jefe sin permisos.",
                    successful=False,
                )
            else:
                login(request, user)
                role = "jefe" if is_boss_login else "trabajador"
                log_activity(
                    request,
                    action=ActivityLog.Action.LOGIN,
                    module="Acceso",
                    description=f"Inicio de sesión como {role}.",
                )
                destination = (
                    "accounts:boss_dashboard"
                    if is_boss_login
                    else "dashboard:forecast"
                )
                return redirect(destination)

        return self._render(
            request,
            active_panel="boss" if is_boss_login else "worker",
            boss_login_form=form if is_boss_login else None,
            worker_login_form=form if not is_boss_login else None,
        )

    def _render(
        self,
        request,
        *,
        active_panel="worker",
        worker_login_form=None,
        boss_login_form=None,
    ):
        return render(
            request,
            self.template_name,
            {
                "active_panel": active_panel,
                "worker_login_form": worker_login_form
                or InstitutionalAuthenticationForm(request, prefix="worker"),
                "boss_login_form": boss_login_form
                or InstitutionalAuthenticationForm(request, prefix="boss"),
            },
        )


class BossRequiredMixin(LoginRequiredMixin, UserPassesTestMixin):
    raise_exception = True

    def test_func(self):
        return self.request.user.is_staff

    def handle_no_permission(self):
        if not self.request.user.is_authenticated:
            return redirect_to_login(
                self.request.get_full_path(),
                self.get_login_url(),
                self.get_redirect_field_name(),
            )
        return HttpResponseForbidden(
            "Este panel es exclusivo para usuarios con rol de jefe."
        )


def _worker_queryset():
    return (
        get_user_model()
        .objects.filter(is_staff=False, is_superuser=False)
        .select_related("operator_profile", "operator_profile__zone")
        .annotate(
            activity_count=Count("h2optima_activity", distinct=True),
            last_activity_at=Max("h2optima_activity__created_at"),
            forecast_count=Count("demand_forecasts", distinct=True),
        )
        .order_by("first_name", "last_name")
    )


def _get_worker(pk):
    return get_object_or_404(_worker_queryset(), pk=pk)


def _boss_context(*, active_section, page_title, page_eyebrow="Centro de supervisión"):
    return {
        "active_section": active_section,
        "page_title": page_title,
        "page_eyebrow": page_eyebrow,
    }


class BossDashboardView(BossRequiredMixin, View):
    template_name = "accounts/boss_dashboard.html"

    def get(self, request):
        today = timezone.localdate()
        user_model = get_user_model()
        context = _boss_context(active_section="summary", page_title="Panel de jefatura")
        context.update(
            {
                "worker_count": user_model.objects.filter(
                    is_staff=False, is_superuser=False
                ).count(),
                "active_count": user_model.objects.filter(
                    is_staff=False, is_superuser=False, is_active=True
                ).count(),
                "today_activity_count": ActivityLog.objects.filter(
                    created_at__date=today
                ).count(),
                "today_forecast_count": DemandForecast.objects.filter(
                    created_at__date=today
                ).count(),
                "recent_workers": _worker_queryset()[:5],
                "recent_activities": ActivityLog.objects.select_related("user")[:8],
            }
        )
        return render(request, self.template_name, context)


class BossWorkersView(BossRequiredMixin, View):
    template_name = "accounts/boss_workers.html"

    def get(self, request):
        search = request.GET.get("buscar", "").strip()
        workers = _worker_queryset()
        if search:
            workers = workers.filter(
                Q(first_name__icontains=search)
                | Q(last_name__icontains=search)
                | Q(email__icontains=search)
                | Q(operator_profile__zone__name__icontains=search)
            )
        context = _boss_context(active_section="workers", page_title="Personal")
        context.update({"workers": workers, "search": search})
        return render(request, self.template_name, context)


class BossWorkerCreateView(BossRequiredMixin, View):
    template_name = "accounts/boss_worker_form.html"

    def get(self, request):
        return self._render(request, InstitutionalRegistrationForm())

    def post(self, request):
        form = InstitutionalRegistrationForm(request.POST)
        credentials = None
        if form.is_valid():
            worker, credentials = form.save(created_by=request.user)
            log_activity(
                request,
                action=ActivityLog.Action.USER_CREATED,
                module="Control de personal",
                description=f"Creó la cuenta de {worker.get_full_name()}.",
                metadata={
                    "worker_id": worker.pk,
                    "worker_email": worker.email,
                    "zone": worker.operator_profile.zone.name,
                },
            )
            form = InstitutionalRegistrationForm()
        return self._render(request, form, credentials=credentials)

    def _render(self, request, form, *, credentials=None):
        context = _boss_context(active_section="create", page_title="Nueva cuenta")
        context.update({"registration_form": form, "credentials": credentials})
        return render(request, self.template_name, context)


class BossWorkerDetailView(BossRequiredMixin, View):
    template_name = "accounts/boss_worker_detail.html"

    def get(self, request, pk):
        worker = _get_worker(pk)
        return self._render(request, worker, WorkerEditForm(user=worker))

    def post(self, request, pk):
        worker = _get_worker(pk)
        action = request.POST.get("action")
        credentials = None
        form = WorkerEditForm(request.POST if action == "update_worker" else None, user=worker)

        if action == "update_worker" and form.is_valid():
            form.save()
            log_activity(
                request,
                action=ActivityLog.Action.PROFILE_UPDATED,
                module="Control de personal",
                description=f"Actualizó el perfil de {worker.get_full_name()}.",
                metadata={"worker_id": worker.pk, "zone": worker.operator_profile.zone.name},
            )
            worker = _get_worker(pk)
            form = WorkerEditForm(user=worker)
        elif action == "toggle_worker":
            worker.is_active = not worker.is_active
            worker.save(update_fields=("is_active",))
            state = "activó" if worker.is_active else "bloqueó"
            log_activity(
                request,
                action=ActivityLog.Action.STATUS_CHANGED,
                module="Control de personal",
                description=f"{state.capitalize()} la cuenta de {worker.get_full_name()}.",
                metadata={"worker_id": worker.pk, "active": worker.is_active},
            )
        elif action == "reset_password":
            profile = worker.operator_profile
            password = generate_initial_password(profile.paternal_surname)
            worker.set_password(password)
            worker.save(update_fields=("password",))
            credentials = {"email": worker.email, "password": password}
            log_activity(
                request,
                action=ActivityLog.Action.PASSWORD_RESET,
                module="Control de personal",
                description=f"Restableció la contraseña de {worker.get_full_name()}.",
                metadata={"worker_id": worker.pk},
            )

        return self._render(request, worker, form, credentials=credentials)

    def _render(self, request, worker, form, *, credentials=None):
        context = _boss_context(active_section="workers", page_title="Detalle del trabajador")
        context.update(
            {
                "worker": worker,
                "worker_form": form,
                "credentials": credentials,
                "recent_activities": worker.h2optima_activity.all()[:10],
            }
        )
        return render(request, self.template_name, context)


class BossActivityView(BossRequiredMixin, View):
    template_name = "accounts/boss_activity.html"

    def get(self, request):
        context = _boss_context(active_section="activity", page_title="Actividad")
        context["activities"] = ActivityLog.objects.select_related("user")[:200]
        return render(request, self.template_name, context)


class BossTodayForecastsView(BossRequiredMixin, View):
    template_name = "accounts/boss_forecasts.html"

    def get(self, request):
        today = timezone.localdate()
        forecasts = DemandForecast.objects.filter(created_at__date=today).select_related(
            "created_by", "zone"
        )
        context = _boss_context(
            active_section="forecasts",
            page_title="Pronósticos de hoy",
            page_eyebrow="Supervisión de resultados",
        )
        context.update(
            {
                "forecasts": forecasts,
                "forecast_scope": "today",
                "forecast_date": today,
            }
        )
        return render(request, self.template_name, context)


class BossWorkerForecastsView(BossRequiredMixin, View):
    template_name = "accounts/boss_forecasts.html"

    def get(self, request, pk):
        worker = _get_worker(pk)
        forecasts = worker.demand_forecasts.select_related("created_by", "zone")
        context = _boss_context(
            active_section="workers",
            page_title=f"Pronósticos de {worker.get_full_name()}",
            page_eyebrow="Historial individual",
        )
        context.update(
            {
                "forecasts": forecasts,
                "forecast_scope": "worker",
                "worker": worker,
            }
        )
        return render(request, self.template_name, context)


class InstitutionalLogoutView(View):
    def post(self, request):
        if request.user.is_authenticated:
            log_activity(
                request,
                action=ActivityLog.Action.LOGOUT,
                module="Acceso",
                description="Cierre de sesión.",
            )
        logout(request)
        return redirect(reverse("accounts:access"))
