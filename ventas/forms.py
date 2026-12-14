"""Formularios de ventas (plan.md §7.7).

El carrito viaja como JSON en un campo oculto; la validación de stock,
pieza única y productos activos vive en `servicios.py` (§8.2), no acá.
"""

from django import forms

from .models import Venta


class VentaForm(forms.Form):
    """Paso 3 de la nueva venta: canal obligatorio."""

    canal = forms.ChoiceField(
        choices=Venta.CANAL_CHOICES,
        widget=forms.Select(
            attrs={
                "class": "w-full rounded-md border border-slate-300 px-3 py-2 text-sm focus:border-slate-500 focus:outline-none",
            }
        ),
        error_messages={"required": "Selecciona el canal de venta."},
    )