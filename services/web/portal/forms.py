import re

from django import forms

NAME_PATTERN = re.compile(r"^[A-Za-zÁÉÍÓÚÜÑáéíóúüñ' -]+$")

# Nombre del campo en la API de ms-usuarios -> nombre del campo en el formulario
API_FIELD_NAMES = {
    "nombres": "given_names",
    "apellido_paterno": "paternal_surname",
    "apellido_materno": "maternal_surname",
    "zona": "zone",
    "whatsapp": "whatsapp",
}

WHATSAPP_PATTERN = re.compile(r"^[0-9 +()-]{10,20}$")


def _check_whatsapp(form, field_name="whatsapp"):
    value = (form.cleaned_data.get(field_name) or "").strip()
    if value and not WHATSAPP_PATTERN.fullmatch(value):
        form.add_error(field_name, "Escribe 10 dígitos, por ejemplo 353 123 4567.")
    return value


class LoginForm(forms.Form):
    username = forms.EmailField(
        label="Correo institucional",
        widget=forms.EmailInput(
            attrs={
                "class": "flip-card__input",
                "placeholder": "usuario@jiquilpan.gob.mx",
                "autocomplete": "username",
            }
        ),
    )
    password = forms.CharField(
        label="Contraseña",
        strip=False,
        widget=forms.PasswordInput(
            attrs={
                "class": "flip-card__input",
                "placeholder": "Contraseña",
                "autocomplete": "current-password",
            }
        ),
    )


class WorkerForm(forms.Form):
    given_names = forms.CharField(
        label="Nombre(s)",
        max_length=120,
        widget=forms.TextInput(attrs={"class": "boss-input", "placeholder": "José de Jesús"}),
    )
    paternal_surname = forms.CharField(
        label="Apellido paterno",
        max_length=80,
        widget=forms.TextInput(attrs={"class": "boss-input", "placeholder": "Téllez"}),
    )
    maternal_surname = forms.CharField(
        label="Apellido materno",
        max_length=80,
        widget=forms.TextInput(attrs={"class": "boss-input", "placeholder": "Olloqui"}),
    )
    zone = forms.ChoiceField(
        label="Región asignada", widget=forms.Select(attrs={"class": "boss-input"})
    )
    whatsapp = forms.CharField(
        label="WhatsApp (opcional)",
        max_length=20,
        required=False,
        widget=forms.TextInput(
            attrs={"class": "boss-input", "placeholder": "353 123 4567", "inputmode": "tel"}
        ),
    )

    def __init__(self, *args, zones=(), **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["zone"].choices = [("", "Selecciona una región")] + [
            (zone["codigo"], zone["nombre"]) for zone in zones
        ]

    def clean(self):
        cleaned_data = super().clean()
        for field_name in ("given_names", "paternal_surname", "maternal_surname"):
            value = (cleaned_data.get(field_name) or "").strip()
            if value and not NAME_PATTERN.fullmatch(value):
                self.add_error(field_name, "Usa únicamente letras, espacios, apóstrofos o guiones.")
            cleaned_data[field_name] = value
        cleaned_data["whatsapp"] = _check_whatsapp(self)
        return cleaned_data

    def to_api(self):
        data = self.cleaned_data
        return {
            "nombres": data["given_names"],
            "apellido_paterno": data["paternal_surname"],
            "apellido_materno": data["maternal_surname"],
            "zona": data["zone"],
            "whatsapp": data["whatsapp"],
        }

    def add_api_errors(self, api_errors):
        """Coloca en cada campo los errores que devolvió ms-usuarios."""
        for key, messages in api_errors.items():
            field = API_FIELD_NAMES.get(key)
            text = " ".join(messages) if isinstance(messages, list) else str(messages)
            self.add_error(field if field in self.fields else None, text)


class WorkerEditForm(WorkerForm):
    maternal_surname = forms.CharField(
        label="Apellido materno",
        max_length=80,
        required=False,
        widget=forms.TextInput(attrs={"class": "boss-input"}),
    )

    @classmethod
    def initial_from(cls, worker):
        return {
            "given_names": worker.get("nombres", ""),
            "paternal_surname": worker.get("apellido_paterno", ""),
            "maternal_surname": worker.get("apellido_materno", ""),
            "zone": (worker.get("zona") or {}).get("codigo", ""),
            "whatsapp": worker.get("whatsapp", ""),
        }


class ZoneOfTheDayForm(forms.Form):
    """El jefe avisa por WhatsApp qué zona le toca hoy a un trabajador."""

    zone = forms.ChoiceField(
        label="Zona que le toca", widget=forms.Select(attrs={"class": "boss-input"})
    )
    day = forms.DateField(
        label="Día",
        widget=forms.DateInput(attrs={"class": "boss-input", "type": "date"}, format="%Y-%m-%d"),
    )
    note = forms.CharField(
        label="Indicaciones (opcional)",
        max_length=500,
        required=False,
        widget=forms.Textarea(
            attrs={
                "class": "boss-input boss-textarea",
                "rows": 3,
                "placeholder": "Ej. Revisa el nivel del tanque antes de las 10:00.",
            }
        ),
    )
    update_region = forms.BooleanField(
        label="Asignar también esta zona como su región en H2Optima",
        required=False,
        initial=True,
        widget=forms.CheckboxInput(attrs={"class": "boss-check"}),
    )

    def __init__(self, *args, zones=(), **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["zone"].choices = [(zone["codigo"], zone["nombre"]) for zone in zones]


class MyWhatsAppForm(forms.Form):
    whatsapp = forms.CharField(
        label="Tu número de WhatsApp",
        max_length=20,
        required=False,
        widget=forms.TextInput(
            attrs={"class": "boss-input", "placeholder": "353 123 4567", "inputmode": "tel"}
        ),
    )

    def clean(self):
        cleaned_data = super().clean()
        cleaned_data["whatsapp"] = _check_whatsapp(self)
        return cleaned_data


class DirectMessageForm(forms.Form):
    """Mensaje libre del jefe al WhatsApp registrado del trabajador."""

    whatsapp = forms.CharField(
        label="Número de WhatsApp del trabajador",
        max_length=20,
        widget=forms.TextInput(
            attrs={"class": "boss-input", "placeholder": "353 123 4567", "inputmode": "tel"}
        ),
    )
    text = forms.CharField(
        label="Mensaje",
        max_length=1000,
        widget=forms.Textarea(
            attrs={
                "class": "boss-input boss-textarea",
                "rows": 3,
                "placeholder": "Escribe el mensaje que le llegará por WhatsApp…",
            }
        ),
    )

    def clean(self):
        cleaned_data = super().clean()
        cleaned_data["whatsapp"] = _check_whatsapp(self)
        return cleaned_data
