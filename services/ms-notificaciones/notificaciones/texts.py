"""Redacción de los mensajes de WhatsApp (formato de WhatsApp: *negritas*, _cursivas_)."""

DAYS = ("lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo")
MONTHS = (
    "enero",
    "febrero",
    "marzo",
    "abril",
    "mayo",
    "junio",
    "julio",
    "agosto",
    "septiembre",
    "octubre",
    "noviembre",
    "diciembre",
)
PRESSURE_ICON = {"alta": "🔴", "media": "🟡", "normal": "🟢"}


def long_date(value):
    day_name = DAYS[value.weekday()].capitalize()
    return f"{day_name} {value.day} de {MONTHS[value.month - 1]} de {value.year}"


def short_date(iso_value):
    year, month, day = iso_value[:10].split("-")
    return f"{day}/{month}/{year}"


def thousands(value):
    return f"{float(value):,.0f}"


def daily_report(*, worker, forecasts, today, comment=""):
    zone = (worker.get("zona") or {}).get("nombre") or "Sin región asignada"
    lines = [
        "💧 *H2Optima · Reporte de hoy*",
        "",
        f"👷 *Trabajador:* {worker['nombre_completo']}",
        f"📍 *Región:* {zone}",
        f"📅 {long_date(today)}",
        "",
    ]
    if forecasts:
        lines.append(f"*Pronósticos generados hoy: {len(forecasts)}*")
        for item in sorted(forecasts, key=lambda forecast: forecast["id"]):
            icon = PRESSURE_ICON.get(item["presion"], "•")
            mode = "manual" if item.get("modo") == "manual" else "automático"
            lines.append(
                f"{icon} Folio #{item['id']} · {item['zona']['nombre']} · "
                f"{short_date(item['fecha_objetivo'])} → *{thousands(item['demanda_m3'])} m³* "
                f"(presión {item['presion']}, {mode})"
            )
        total = sum(float(item["demanda_m3"]) for item in forecasts)
        lines += ["", f"Demanda total estimada: *{thousands(total)} m³*"]
    else:
        lines.append("Hoy no se generaron pronósticos.")
    if comment:
        lines += ["", f"📝 *Comentario:* {comment}"]
    lines += ["", "_Enviado desde H2Optima_"]
    return "\n".join(lines)


def zone_of_the_day(*, worker, zone, boss_name, day, note=""):
    first_name = (worker.get("nombres") or worker["nombre_completo"]).split(" ")[0]
    lines = [
        "💧 *H2Optima · Zona del día*",
        "",
        f"Hola {first_name}, el {long_date(day).lower()} te toca la zona "
        f"*{zone['nombre']}* ({zone['codigo']}).",
    ]
    if note:
        lines += ["", f"📝 *Indicaciones:* {note}"]
    lines += [
        "",
        "Recuerda generar tus pronósticos en H2Optima y enviar tu reporte al terminar.",
        f"— {boss_name}, Jefatura",
    ]
    return "\n".join(lines)


def direct_message(*, worker, boss_name, text):
    first_name = (worker.get("nombres") or worker["nombre_completo"]).split(" ")[0]
    return "\n".join(
        [
            "💧 *H2Optima · Mensaje de Jefatura*",
            "",
            f"Hola {first_name}:",
            text,
            "",
            f"— {boss_name}, Jefatura",
        ]
    )
