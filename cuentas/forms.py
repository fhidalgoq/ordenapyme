"""Formularios de cuentas (plan.md §7.1).

El login usa email como identificador; los errores son siempre genéricos para
no revelar si el email existe (RN-16 y §7.1 del plan).
"""

from django.contrib.auth import forms as auth_forms
from django import forms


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