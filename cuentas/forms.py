"""Formularios de cuentas (plan.md §7.1 y §7.11).

El login usa email como identificador; los errores son siempre genéricos para
no revelar si el email existe (RN-16 y §7.1 del plan). La configuración (§7.11)
usa dos formularios que la vista distingue con un campo oculto `accion`.
"""

import re

from django.contrib.auth import forms as auth_forms
from django import forms

from .models import Negocio, Usuario


class LoginForm(auth_forms.AuthenticationForm):
    """Autenticación por email con mensajes genéricos."""

    _CLASES_CAMPO = (
        "w-full rounded-md border border-slate-300 px-3 py-2 text-sm "
        "focus:border-slate-500 focus:outline-none focus:ring-1 focus:ring-slate-400"
    )

    username = forms.EmailField(
        label="Email",
        widget=forms.EmailInput(
            attrs={"autocomplete": "email", "autofocus": True, "class": _CLASES_CAMPO}
        ),
    )
    password = forms.CharField(
        label="Contraseña",
        strip=False,
        widget=forms.PasswordInput(
            attrs={"autocomplete": "current-password", "class": _CLASES_CAMPO}
        ),
    )

    error_messages = {
        # §7.1: el error es siempre genérico; no revela si el email existe.
        "invalid_login": "Email o contraseña incorrectos.",
        "inactive": "Email o contraseña incorrectos.",
    }


_CLASES_CAMPO = (
    "w-full rounded-md border border-slate-300 px-3 py-2 text-sm "
    "focus:border-slate-500 focus:outline-none focus:ring-1 focus:ring-slate-400"
)

_RE_COLOR = re.compile(r"^#[0-9A-Fa-f]{6}$")
_TAMANO_LOGO_MAX = 2 * 1024 * 1024  # 2 MB (§7.11)


class NegocioForm(forms.ModelForm):
    """Datos del negocio en configuración (§7.11). Solo admin.

    El token se normaliza y valida su unicidad en `Negocio.clean()`; aquí solo
    se validan el formato del color y el tipo/tamaño del logo.
    """

    class Meta:
        model = Negocio
        fields = ["nombre", "rut", "logo", "color", "token"]
        widgets = {
            "nombre": forms.TextInput(attrs={"class": _CLASES_CAMPO}),
            "rut": forms.TextInput(attrs={"class": _CLASES_CAMPO, "placeholder": "12.345.678-9"}),
            "color": forms.TextInput(attrs={"class": _CLASES_CAMPO, "placeholder": "#0E2841"}),
            "token": forms.TextInput(
                attrs={"class": _CLASES_CAMPO, "placeholder": "juegaconce"}
            ),
        }

    def clean_color(self):
        color = self.cleaned_data["color"]
        if not _RE_COLOR.match(color):
            raise forms.ValidationError("El color debe tener el formato #RRGGBB.")
        return color

    def clean_logo(self):
        logo = self.cleaned_data.get("logo")
        if logo is None:
            return logo
        contenido = getattr(logo, "content_type", "") or ""
        nombre = (getattr(logo, "name", "") or "").lower()
        es_imagen = contenido in ("image/png", "image/jpeg") or nombre.endswith(
            (".png", ".jpg", ".jpeg")
        )
        if not es_imagen:
            raise forms.ValidationError("El logo debe ser un archivo PNG o JPG.")
        if logo.size > _TAMANO_LOGO_MAX:
            raise forms.ValidationError("El logo no puede superar los 2 MB.")
        return logo


class VendedorForm(forms.Form):
    """Creación de vendedores desde configuración (§7.11).

    El email debe ser único en todo el sistema; la contraseña temporal lleva al
    menos 10 caracteres. `rol` y `negocio` los fija la vista.
    """

    accion = forms.CharField(widget=forms.HiddenInput(), required=False)

    email = forms.EmailField(
        label="Email",
        widget=forms.EmailInput(attrs={"class": _CLASES_CAMPO, "autocomplete": "off"}),
    )
    nombre = forms.CharField(
        label="Nombre", max_length=120,
        widget=forms.TextInput(attrs={"class": _CLASES_CAMPO}),
    )
    password = forms.CharField(
        label="Contraseña temporal",
        min_length=10,
        strip=False,
        widget=forms.PasswordInput(
            attrs={"class": _CLASES_CAMPO, "autocomplete": "new-password", "minlength": 10}
        ),
    )

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if Usuario.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("Ya existe un usuario con ese email.")
        return email