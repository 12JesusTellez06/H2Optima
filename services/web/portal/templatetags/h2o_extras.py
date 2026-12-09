"""Filtros de plantilla del portal."""

import re

from django import template
from django.utils.html import escape
from django.utils.safestring import mark_safe

register = template.Library()

# Mismo formato que WhatsApp: *negritas*, _cursivas_ y ~tachado~.
_EDGE_BEFORE = r"(^|[\s(¿¡>])"
_EDGE_AFTER = r"(?=$|[\s.,;:!?)<])"
_RULES = (
    (re.compile(_EDGE_BEFORE + r"\*([^*\n]+?)\*" + _EDGE_AFTER, re.M), r"\1<strong>\2</strong>"),
    (re.compile(_EDGE_BEFORE + r"_([^_\n]+?)_" + _EDGE_AFTER, re.M), r"\1<em>\2</em>"),
    (re.compile(_EDGE_BEFORE + r"~([^~\n]+?)~" + _EDGE_AFTER, re.M), r"\1<s>\2</s>"),
)


@register.filter
def whatsapp(text):
    """Muestra el texto como se ve en WhatsApp (el HTML del usuario se escapa)."""
    html = escape(text or "")
    for pattern, replacement in _RULES:
        html = pattern.sub(replacement, html)
    return mark_safe(html)


@register.filter
def whatsapp_plain(text):
    """Texto de WhatsApp sin marcas (*, _, ~) ni saltos de línea, para resúmenes."""
    plain = re.sub(r"[*_~]", "", str(text or ""))
    return " ".join(plain.split())


@register.filter
def initials(name):
    """«Carlos Daniel Téllez» → «CT» (para los avatares)."""
    particles = {"de", "del", "la", "las", "los", "y"}
    words = [
        word
        for word in str(name or "").split()
        if word[:1].isalpha() and word.lower() not in particles
    ]
    if not words:
        return "?"
    if len(words) == 1:
        return words[0][:2].upper()
    # Nombre(s) + apellidos: se toma el primer nombre y el apellido paterno.
    surname = words[1] if len(words) <= 3 else words[len(words) - 2]
    return (words[0][0] + surname[0]).upper()
