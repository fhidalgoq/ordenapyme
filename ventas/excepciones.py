"""Excepciones propias del dominio de ventas (plan.md §8.4).

Cada excepción lleva un mensaje en español listo para mostrar al usuario.
Heredan de `ErrorDeNegocio` (inventario.excepciones) para que las vistas
puedan capturar todos los errores de regla de negocio con un solo `except`.
"""

from inventario.excepciones import ErrorDeNegocio


class VentaNoAnulable(ErrorDeNegocio):
    """La venta no cumple las condiciones para anularse (RN-05)."""


class CarritoVacio(ErrorDeNegocio):
    """El carrito de la venta está vacío: no hay nada que vender."""