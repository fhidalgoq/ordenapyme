"""Formularios de inventario (plan.md §7.3–7.5 y §6).

El stock nunca se edita a mano: solo cambia por movimientos (§8.1), por lo que
`ProductoForm` no incluye el campo `stock`. Las categorías y los proveedores se
filtran por el negocio de la sesión (el formulario recibe `negocio`).
"""

from django import forms

from .models import Categoria, Proveedor, Producto

_CLASES_CAMPO = (
    "w-full rounded-md border border-slate-300 px-3 py-2 text-sm "
    "focus:border-slate-500 focus:outline-none focus:ring-1 focus:ring-slate-400"
)


def _attrs(**extra):
    attrs = {"class": _CLASES_CAMPO}
    attrs.update(extra)
    return attrs


class ProductoForm(forms.ModelForm):
    """Alta y edición de productos. El negocio lo asigna la vista."""

    class Meta:
        model = Producto
        fields = [
            "sku",
            "nombre",
            "descripcion",
            "categoria",
            "proveedor",
            "condicion",
            "precio_venta",
            "costo",
            "stock_minimo",
            "pieza_unica",
            "foto",
        ]
        widgets = {
            "sku": forms.TextInput(attrs=_attrs(placeholder="EJ-001")),
            "nombre": forms.TextInput(attrs=_attrs()),
            "descripcion": forms.Textarea(attrs=_attrs(rows=3)),
            "categoria": forms.Select(attrs=_attrs()),
            "proveedor": forms.Select(attrs=_attrs()),
            "condicion": forms.Select(attrs=_attrs()),
            "precio_venta": forms.NumberInput(attrs=_attrs(min="0")),
            "costo": forms.NumberInput(attrs=_attrs(min="0")),
            "stock_minimo": forms.NumberInput(attrs=_attrs(min="0")),
            "pieza_unica": forms.CheckboxInput(),
            "foto": forms.ClearableFileInput(),
        }

    def __init__(self, *args, negocio=None, **kwargs):
        super().__init__(*args, **kwargs)
        if negocio is not None:
            self.fields["categoria"].queryset = Categoria.objects.filter(
                negocio=negocio
            )
            self.fields["proveedor"].queryset = Proveedor.objects.filter(
                negocio=negocio
            )


class MovimientoEntradaForm(forms.Form):
    """Registro de entrada (§7.5): suma stock; el costo es opcional."""

    cantidad = forms.IntegerField(
        label="Cantidad", min_value=1, widget=forms.NumberInput(attrs=_attrs(min="1"))
    )
    costo_unitario = forms.IntegerField(
        label="Costo unitario (opcional)",
        required=False,
        min_value=0,
        widget=forms.NumberInput(attrs=_attrs(min="0")),
    )
    motivo = forms.CharField(
        label="Motivo", max_length=160, widget=forms.TextInput(attrs=_attrs())
    )


class MovimientoSalidaForm(forms.Form):
    """Registro de salida (§7.5): el motivo es obligatorio."""

    cantidad = forms.IntegerField(
        label="Cantidad", min_value=1, widget=forms.NumberInput(attrs=_attrs(min="1"))
    )
    motivo = forms.CharField(
        label="Motivo (merma, regalo, uso interno…)",
        max_length=160,
        widget=forms.TextInput(attrs=_attrs()),
    )


class MovimientoAjusteForm(forms.Form):
    """Ajuste por conteo físico (§7.5 y §8.1 `ajustar_stock`)."""

    stock_nuevo = forms.IntegerField(
        label="Stock nuevo (conteo físico)",
        min_value=0,
        widget=forms.NumberInput(attrs=_attrs(min="0")),
    )
    motivo = forms.CharField(
        label="Motivo", max_length=160, widget=forms.TextInput(attrs=_attrs())
    )