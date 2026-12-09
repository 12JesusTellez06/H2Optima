"""Generación de credenciales institucionales.

Correo: dos primeras letras de cada nombre y apellido (sin conectores como
"de"), dos dígitos aleatorios en cualquier posición y el dominio
@jiquilpan.gob.mx.  Contraseña inicial: apellido paterno sin acentos, con
mayúscula inicial y una @ al final.
"""

import re
import secrets
import unicodedata

from django.contrib.auth import get_user_model

INSTITUTIONAL_DOMAIN = "jiquilpan.gob.mx"
IGNORED_NAME_PARTS = {"de", "del", "la", "las", "los", "y"}
NAME_PATTERN = re.compile(r"^[A-Za-zÁÉÍÓÚÜÑáéíóúüñ' -]+$")


def _ascii_words(value):
    normalized = unicodedata.normalize("NFKD", value.strip())
    ascii_value = normalized.encode("ascii", "ignore").decode("ascii").lower()
    return [word for word in re.findall(r"[a-z]+", ascii_value) if word]


def _significant_words(value):
    words = _ascii_words(value)
    significant = [word for word in words if word not in IGNORED_NAME_PARTS]
    return significant or words


def build_email_base(given_names, paternal_surname, maternal_surname):
    words = (
        _significant_words(given_names)
        + _significant_words(paternal_surname)
        + _significant_words(maternal_surname)
    )
    return "".join(word[:2] for word in words)


def insert_random_digits(value, random_source=None):
    random_source = random_source or secrets.SystemRandom()
    result = value
    for _ in range(2):
        digit = str(random_source.randrange(10))
        position = random_source.randrange(len(result) + 1)
        result = f"{result[:position]}{digit}{result[position:]}"
    return result


def generate_unique_email(given_names, paternal_surname, maternal_surname):
    user_model = get_user_model()
    base = build_email_base(given_names, paternal_surname, maternal_surname)
    for _ in range(100):
        email = f"{insert_random_digits(base)}@{INSTITUTIONAL_DOMAIN}"
        if not user_model.objects.filter(username=email).exists():
            return email
    raise RuntimeError("No fue posible generar un correo institucional único.")


def generate_initial_password(paternal_surname):
    surname = "".join(_significant_words(paternal_surname))
    return f"{surname[:1].upper()}{surname[1:]}@"


def normalize_whatsapp(value):
    """Convierte un número capturado a formato internacional sin signos.

    "353 123 4567" -> "523531234567" (se asume México si tiene 10 dígitos).
    Devuelve "" si viene vacío y lanza ValueError si no es un número válido.
    """
    digits = "".join(character for character in (value or "") if character.isdigit())
    if not digits:
        return ""
    if len(digits) == 10:
        digits = f"52{digits}"
    if not 11 <= len(digits) <= 15:
        raise ValueError("Escribe un número de 10 dígitos o con lada internacional.")
    return digits
