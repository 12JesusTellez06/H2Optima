import random
from datetime import timedelta
from decimal import Decimal

from django.core.management.base import BaseCommand
from django.utils import timezone

from zonas.models import DailyIncidentAggregate, TelemetryReading, Zone

OFFICIAL_SOURCE = (
    "https://d.jiquilpan.gob.mx/"
    "ayuntamiento_sevac_2024_2t_inventario-de-bienes-muebles-e-inmuebles-2024-2do-trimestre_070824131453.pdf"
)

ZONES = (
    ("JIQ-CEN", "Centro", "Colonia", "59510", 1380),
    ("JIQ-18M", "18 de Marzo", "Fraccionamiento", "", 1080),
    ("JIQ-ARB", "Arboledas", "Fraccionamiento", "", 940),
    ("JIQ-CAM", "Camelinas", "Fraccionamiento", "", 1010),
    ("JIQ-CAN", "Candelillas", "Fraccionamiento", "", 930),
    ("JIQ-FRE", "El Fresno", "Fraccionamiento", "", 990),
    ("JIQ-EST", "El Estadio", "Colonia", "", 1160),
    ("JIQ-IND", "Independencia", "Colonia", "", 1120),
    ("JIQ-SEL", "La Selva", "Colonia", "", 970),
    ("JIQ-PAL", "Las Palmas", "Colonia", "", 1050),
)


class Command(BaseCommand):
    help = "Carga zonas reales de Jiquilpan y telemetría sintética reproducible."

    def add_arguments(self, parser):
        parser.add_argument(
            "--si-vacio",
            action="store_true",
            help="Solo carga datos cuando todavía no existe ninguna zona.",
        )

    def handle(self, *args, **options):
        if options["si_vacio"] and Zone.objects.exists():
            self.stdout.write("Las zonas ya existen; no se modificó el catálogo.")
            return
        today = timezone.localdate()
        randomizer = random.Random(20261002)
        for index, (code, name, settlement_type, postal_code, baseline) in enumerate(ZONES):
            zone, _ = Zone.objects.update_or_create(
                code=code,
                defaults={
                    "name": name,
                    "settlement_type": settlement_type,
                    "postal_code": postal_code,
                    "official_reference": OFFICIAL_SOURCE,
                    "is_active": True,
                },
            )
            for days_ago in range(30, -1, -1):
                observed_on = today - timedelta(days=days_ago)
                weekday_factor = 1.04 if observed_on.weekday() >= 5 else 1.0
                trend = (30 - days_ago) * 0.7
                consumption = baseline * weekday_factor + trend + randomizer.uniform(-42, 42)
                tank_level = 72 - index * 1.7 + randomizer.uniform(-7, 7)
                supply_hours = 10.5 - index * 0.18 + randomizer.uniform(-0.7, 0.7)
                TelemetryReading.objects.update_or_create(
                    zone=zone,
                    observed_on=observed_on,
                    defaults={
                        "consumption_m3": Decimal(f"{max(consumption, 100):.2f}"),
                        "tank_level_pct": Decimal(f"{min(max(tank_level, 25), 95):.2f}"),
                        "supply_hours": Decimal(f"{min(max(supply_hours, 4), 18):.2f}"),
                        "source": TelemetryReading.Source.SIMULATED,
                        "quality_score": Decimal("95.00"),
                    },
                )
                DailyIncidentAggregate.objects.update_or_create(
                    zone=zone,
                    reported_on=observed_on,
                    defaults={
                        "leak_reports": randomizer.choices((0, 1, 2), (75, 22, 3))[0],
                        "no_water_reports": randomizer.choices((0, 1, 2), (82, 16, 2))[0],
                        "source": DailyIncidentAggregate.Source.SIMULATED,
                    },
                )

        self.stdout.write(
            self.style.SUCCESS(
                f"Catálogo cargado: {len(ZONES)} zonas reales y 31 días "
                "de datos de demostración por zona."
            )
        )
