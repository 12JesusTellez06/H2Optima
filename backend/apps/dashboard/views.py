from datetime import timedelta

from django.contrib.auth.mixins import LoginRequiredMixin
from django.db.models import Avg, Count, Sum
from django.shortcuts import redirect
from django.utils import timezone
from django.views import View
from django.views.generic import TemplateView

from apps.accounts.activity import log_activity
from apps.accounts.models import ActivityLog
from apps.geography.models import Zone
from apps.telemetry.models import TelemetryReading


class HomeRedirectView(View):
    """Send localhost visitors directly to the correct institutional page."""

    def get(self, request):
        if not request.user.is_authenticated:
            return redirect("accounts:access")
        if request.user.is_staff:
            return redirect("accounts:boss_dashboard")
        return redirect("dashboard:forecast")


def prediction_date_context():
    first_reading = TelemetryReading.objects.order_by("observed_on").first()
    return {
        "zones": Zone.objects.filter(is_active=True),
        "min_prediction_date": (
            first_reading.observed_on + timedelta(days=7)
            if first_reading
            else timezone.localdate()
        ),
        "max_prediction_date": timezone.localdate() + timedelta(days=15),
    }


class ForecastView(LoginRequiredMixin, TemplateView):
    template_name = "dashboard/index.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(prediction_date_context())
        return context

    def get(self, request, *args, **kwargs):
        log_activity(
            request,
            action=ActivityLog.Action.VIEW,
            module="Pronóstico",
            description="Consultó el módulo de pronóstico.",
        )
        return super().get(request, *args, **kwargs)


class MethodologyView(LoginRequiredMixin, TemplateView):
    template_name = "dashboard/methodology.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(prediction_date_context())
        context["daily_history"] = (
            TelemetryReading.objects.values("observed_on")
            .annotate(
                total_consumption=Sum("consumption_m3"),
                average_tank=Avg("tank_level_pct"),
                zones_count=Count("zone", distinct=True),
            )
            .order_by("-observed_on")
        )
        return context

    def get(self, request, *args, **kwargs):
        log_activity(
            request,
            action=ActivityLog.Action.VIEW,
            module="Metodología",
            description="Consultó metodología e historial operativo.",
        )
        return super().get(request, *args, **kwargs)
