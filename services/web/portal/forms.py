import re

from django import forms

NAME_PATTERN = re.compile(r"^[A-Za-zÁÉÍÓÚÜÑáéíóúüñ' -]+$")

# Nombre del campo en la API de ms-usuarios -> nombre del campo en el formulario
API_FIELD_NAMES = {
    "nombres": "given_names",
    "apellido_paterno": "paternal_surname",
    "apellido_materno": "maternal_surname",
    "zona": "zone",
}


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
        return cleaned_data

    def to_api(self):
        data = self.cleaned_data
        return {
            "nombres": data["given_names"],
            "apellido_paterno": data["paternal_surname"],
            "apellido_materno": data["maternal_surname"],
            "zona": data["zone"],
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
        }
