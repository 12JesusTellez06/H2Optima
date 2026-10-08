from django.contrib.auth import get_user_model, login, logout
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.contrib.auth.views import redirect_to_login
from django.db.models import Count, Max, Q
from django.http import HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views import View

from .activity import log_activity
from .forms import InstitutionalAuthenticationForm, InstitutionalRegistrationForm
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


class BossDashboardView(BossRequiredMixin, View):
    template_name = "accounts/boss_dashboard.html"

    def get(self, request):
        return self._render(request)

    def post(self, request):
        action = request.POST.get("action")
        credentials = None
        registration_form = InstitutionalRegistrationForm()

        if action == "create_worker":
            registration_form = InstitutionalRegistrationForm(request.POST)
            if registration_form.is_valid():
                worker, credentials = registration_form.save(created_by=request.user)
                log_activity(
                    request,
                    action=ActivityLog.Action.USER_CREATED,
                    module="Control de personal",
                    description=f"Creó la cuenta de {worker.get_full_name()}.",
                    metadata={"worker_id": worker.pk, "worker_email": worker.email},
                )
                registration_form = InstitutionalRegistrationForm()
        elif action in {"toggle_worker", "reset_password"}:
            worker = get_object_or_404(
                get_user_model().objects.filter(is_staff=False, is_superuser=False),
                pk=request.POST.get("worker_id"),
            )
            if action == "toggle_worker":
                worker.is_active = not worker.is_active
                worker.save(update_fields=("is_active",))
                state = "activó" if worker.is_active else "bloqueó"
                log_activity(
                    request,
                    action=ActivityLog.Action.STATUS_CHANGED,
                    module="Control de personal",
                    description=(
                        f"{state.capitalize()} la cuenta de {worker.get_full_name()}."
                    ),
                    metadata={"worker_id": worker.pk, "active": worker.is_active},
                )
            else:
                profile = getattr(worker, "operator_profile", None)
                paternal_surname = (
                    profile.paternal_surname
                    if profile
                    else worker.last_name.split()[0]
                )
                password = generate_initial_password(paternal_surname)
                worker.set_password(password)
                worker.save(update_fields=("password",))
                credentials = {"email": worker.email, "password": password}
                log_activity(
                    request,
                    action=ActivityLog.Action.PASSWORD_RESET,
                    module="Control de personal",
                    description=(
                        f"Restableció la contraseña de {worker.get_full_name()}."
                    ),
                    metadata={"worker_id": worker.pk},
                )

        return self._render(
            request,
            registration_form=registration_form,
            credentials=credentials,
        )

    def _render(self, request, *, registration_form=None, credentials=None):
        user_model = get_user_model()
        search = request.GET.get("buscar", "").strip()
        workers = (
            user_model.objects.filter(is_staff=False, is_superuser=False)
            .annotate(
                activity_count=Count("h2optima_activity", distinct=True),
                last_activity_at=Max("h2optima_activity__created_at"),
                forecast_count=Count("demand_forecasts", distinct=True),
            )
            .order_by("first_name", "last_name")
        )
        if search:
            workers = workers.filter(
                Q(first_name__icontains=search)
                | Q(last_name__icontains=search)
                | Q(email__icontains=search)
            )

        today = timezone.localdate()
        context = {
            "registration_form": registration_form
            or InstitutionalRegistrationForm(),
            "credentials": credentials,
            "workers": workers,
            "activities": ActivityLog.objects.select_related("user")[:80],
            "search": search,
            "worker_count": user_model.objects.filter(
                is_staff=False, is_superuser=False
            ).count(),
            "active_count": user_model.objects.filter(
                is_staff=False, is_superuser=False, is_active=True
            ).count(),
            "today_activity_count": ActivityLog.objects.filter(
                created_at__date=today
            ).count(),
            "today_forecast_count": ActivityLog.objects.filter(
                created_at__date=today,
                action=ActivityLog.Action.FORECAST,
            ).count(),
        }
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
