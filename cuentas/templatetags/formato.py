"""Filtros de formato de la interfaz (plan.md §10).

- `clp`: formatea pesos chilenos como `$19.900` (punto de miles, sin decimales).
- `fecha_corta`: formatea fechas como `10-12-2026`.
"""

from django import template
from django.template.defaultfilters import stringfilter

register = template.Library()


@register.filter(name="clp")
@stringfilter
def clp(valor):
    """Convierte un entero (o numérico) en pesos chilenos: `$19.900`."""
    try:
        numero = int(valor)
    except (TypeError, ValueError):
        return valor
    negativo = numero < 0
    texto = f"{abs(numero):,}".replace(",", ".")
    return f"-${texto}" if negativo else f"${texto}"


@register.filter(name="fecha_corta")
def fecha_corta(valor):
    """Formatea una fecha como `10-12-2026` (d-m-Y)."""
    if valor in (None, ""):
        return ""
    try:
        return valor.strftime("%d-%m-%Y")
    except AttributeError:
        return valor