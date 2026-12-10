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


def valve_time(forecast):
    """«10 h 43 min» con el plan de la llave guardado en el pronóstico (si existe)."""
    plan = (forecast.get("procedencia") or {}).get("valvula") or {}
    minutes = plan.get("minutos")
    if not minutes:
        return ""
    hours, rest = divmod(int(minutes), 60)
    return f"{hours} h {rest:02d} min" if hours else f"{rest} min"


def _forecast_line(item):
    icon = PRESSURE_ICON.get(item["presion"], "•")
    mode = "manual" if item.get("modo") == "manual" else "automático"
    line = (
        f"{icon} Folio #{item['id']} · {item['zona']['nombre']} · "
        f"{short_date(item['fecha_objetivo'])} → *{thousands(item['demanda_m3'])} m³* "
        f"(presión {item['presion']}, {mode})"
    )
    valve = valve_time(item)
    return f"{line}\n      🚰 Llave abierta: {valve}" if valve else line


def _single_forecast(item):
    mode = "manual" if item.get("modo") == "manual" else "automático"
    icon = PRESSURE_ICON.get(item["presion"], "•")
    lines = [
        f"*Tandeo · Folio #{item['id']}*",
        f"🏘️ Colonia: *{item['zona']['nombre']}*",
        f"🗓️ Para el: {short_date(item['fecha_objetivo'])}",
        f"💧 Demanda estimada: *{thousands(item['demanda_m3'])} m³*",
    ]
    if item.get("inferior_m3") and item.get("superior_m3"):
        lines.append(
            f"↔️ Rango: {thousands(item['inferior_m3'])} – {thousands(item['superior_m3'])} m³"
        )
    lines.append(f"{icon} Presión de demanda: {item['presion']}")
    valve = valve_time(item)
    if valve:
        plan = item["procedencia"]["valvula"]
        lines.append(f"🚰 Llave abierta: *{valve}* ({plan.get('caudal_lps', '—')} L/s)")
    lines.append(f"⚙️ Captura: {mode}")
    return lines


def daily_report(*, worker, forecasts, today, comment="", single=False, total_today=None):
    """Reporte de hoy: todos los tandeos del día o uno solo que eligió el trabajador."""
    zone = (worker.get("zona") or {}).get("nombre") or "Sin región asignada"
    title = "Reporte de tandeo" if single else "Reporte de hoy"
    lines = [
        f"💧 *H2Optima · {title}*",
        "",
        f"👷 *Trabajador:* {worker['nombre_completo']}",
        f"📍 *Región:* {zone}",
        f"📅 {long_date(today)}",
        "",
    ]
    if single and forecasts:
        lines += _single_forecast(forecasts[0])
        if total_today and total_today > 1:
            lines += ["", f"_Hoy generó {total_today} tandeos; este es el que eligió reportar._"]
    elif forecasts:
        lines.append(f"*Tandeos de hoy: {len(forecasts)}*")
        for item in sorted(forecasts, key=lambda forecast: forecast["id"]):
            lines.append(_forecast_line(item))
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
