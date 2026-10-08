import re

from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.models import Group

from .services import generate_initial_password, generate_unique_email

NAME_PATTERN = re.compile(r"^[A-Za-zÁÉÍÓÚÜÑáéíóúüñ' -]+$")


class InstitutionalAuthenticationForm(AuthenticationForm):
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


class InstitutionalRegistrationForm(forms.Form):
    given_names = forms.CharField(
        label="Nombre(s)",
        max_length=120,
        widget=forms.TextInput(
            attrs={"class": "flip-card__input", "placeholder": "José de Jesús"}
        ),
    )
    paternal_surname = forms.CharField(
        label="Apellido paterno",
        max_length=80,
        widget=forms.TextInput(
            attrs={"class": "flip-card__input", "placeholder": "Téllez"}
        ),
    )
    maternal_surname = forms.CharField(
        label="Apellido materno",
        max_length=80,
        widget=forms.TextInput(
            attrs={"class": "flip-card__input", "placeholder": "Olloqui"}
        ),
    )

    def clean(self):
        cleaned_data = super().clean()
        for field_name in ("given_names", "paternal_surname", "maternal_surname"):
            value = cleaned_data.get(field_name, "").strip()
            if value and not NAME_PATTERN.fullmatch(value):
                self.add_error(
                    field_name,
                    "Usa únicamente letras, espacios, apóstrofos o guiones.",
                )
            cleaned_data[field_name] = value
        return cleaned_data

    def save(self, *, created_by=None):
        from .models import OperatorProfile

        given_names = self.cleaned_data["given_names"]
        paternal_surname = self.cleaned_data["paternal_surname"]
        maternal_surname = self.cleaned_data["maternal_surname"]
        email = generate_unique_email(given_names, paternal_surname, maternal_surname)
        password = generate_initial_password(paternal_surname)
        user = get_user_model().objects.create_user(
            username=email,
            email=email,
            password=password,
            first_name=given_names,
            last_name=f"{paternal_surname} {maternal_surname}".strip(),
        )
        operator_group, _ = Group.objects.get_or_create(name="Operadores H2Optima")
        user.groups.add(operator_group)
        OperatorProfile.objects.create(
            user=user,
            paternal_surname=paternal_surname,
            maternal_surname=maternal_surname,
            created_by=created_by,
        )
        return user, {"email": email, "password": password}
