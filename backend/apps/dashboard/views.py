from datetime import timedelta

from django.db.models import Avg, Count, Sum
from django.utils import timezone
from django.views.generic import TemplateView

from apps.geography.models import Zone
from apps.telemetry.models import TelemetryReading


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


class ForecastView(TemplateView):
    template_name = "dashboard/index.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(prediction_date_context())
        return context


class MethodologyView(TemplateView):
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
