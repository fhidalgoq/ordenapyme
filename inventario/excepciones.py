"""Excepciones propias del dominio de inventario (plan.md §8.4).

Cada excepción lleva un mensaje en español listo para mostrar al usuario.
Las excepciones de ventas (`VentaNoAnulable`, `CarritoVacio`) se crearán en P5
dentro de `ventas/excepciones.py`.
"""


class ErrorDeNegocio(Exception):
    """Base de todos los errores de regla de negocio."""


class StockInsuficiente(ErrorDeNegocio):
    """No hay stock suficiente para la operación solicitada (RN-02)."""

    def __init__(self, mensaje, *, producto=None, disponible=0, pedido=0):
        super().__init__(mensaje)
        self.producto = producto
        self.disponible = disponible
        self.pedido = pedido


class PiezaUnicaError(ErrorDeNegocio):
    """La operación viola la regla de pieza única (RN-01)."""


class ProductoInactivoError(ErrorDeNegocio):
    """El producto está inactivo y no puede operar con él (RN-09)."""


class ArchivoInvalido(ErrorDeNegocio):
    """El archivo del importador CSV no cumple el formato esperado."""