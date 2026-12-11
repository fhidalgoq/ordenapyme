"""Servicios de inventario (plan.md §8.1).

Reglas de stock: viven acá, no en las vistas (AGENTS.md §6.1–6.3).
Todo cambio de stock ocurre dentro de `transaction.atomic()` con
`select_for_update()` sobre el producto antes de leer o modificar su stock.
"""

from django.db import transaction
from django.utils import timezone

from .excepciones import ErrorDeNegocio, PiezaUnicaError, StockInsuficiente
from .models import Movimiento, Producto


def _bloquear_producto(negocio, producto) -> Producto:
    """Devuelve el producto bloqueado y verifica que pertenezca al negocio (RN-07)."""
    producto = (
        Producto.objects.select_for_update()
        .filter(pk=producto.pk, negocio_id=negocio.id)
        .first()
    )
    if producto is None:
        raise ErrorDeNegocio("El producto no pertenece a este negocio.")
    return producto


@transaction.atomic
def registrar_entrada(
    *, negocio, producto, cantidad, costo_unitario=None, motivo, usuario
) -> Movimiento:
    """Registra una entrada de stock y crea el movimiento correspondiente."""
    if cantidad <= 0:
        raise ValueError("La cantidad debe ser mayor que cero.")
    if not motivo.strip():
        raise ValueError("El motivo es obligatorio.")

    producto = _bloquear_producto(negocio, producto)

    if producto.pieza_unica:
        if producto.stock == 1:
            raise ErrorDeNegocio("Esta pieza única ya está en stock.")
        if cantidad != 1:
            raise PiezaUnicaError(
                "Una pieza única solo puede ingresarse de a una unidad."
            )

    producto.stock += cantidad
    producto.ultimo_movimiento = timezone.now()
    campos = ["stock", "ultimo_movimiento"]
    if costo_unitario is not None:
        producto.costo = costo_unitario
        campos.append("costo")
    producto.save(update_fields=campos)

    return Movimiento.objects.create(
        negocio=negocio,
        producto=producto,
        tipo="entrada",
        cantidad=cantidad,
        costo_unitario=costo_unitario,
        motivo=motivo,
        usuario=usuario,
    )


@transaction.atomic
def registrar_salida(*, negocio, producto, cantidad, motivo, usuario) -> Movimiento:
    """Registra una salida de stock y crea el movimiento correspondiente."""
    if cantidad <= 0:
        raise ValueError("La cantidad debe ser mayor que cero.")
    if not motivo.strip():
        raise ValueError("El motivo es obligatorio.")

    producto = _bloquear_producto(negocio, producto)

    if producto.pieza_unica and cantidad != 1:
        raise PiezaUnicaError(
            "Una pieza única solo puede sacarse de a una unidad."
        )
    if cantidad > producto.stock:
        raise StockInsuficiente(
            f"No puedes sacar {cantidad} unidades: hay {producto.stock} disponibles.",
            producto=producto,
            disponible=producto.stock,
            pedido=cantidad,
        )

    producto.stock -= cantidad
    producto.ultimo_movimiento = timezone.now()
    producto.save(update_fields=["stock", "ultimo_movimiento"])

    return Movimiento.objects.create(
        negocio=negocio,
        producto=producto,
        tipo="salida",
        cantidad=cantidad,
        motivo=motivo,
        usuario=usuario,
    )


@transaction.atomic
def ajustar_stock(
    *, negocio, producto, stock_nuevo, motivo, usuario
) -> Movimiento | None:
    """Fija el stock del producto y crea un movimiento de ajuste.

    Devuelve `None` si el stock no cambia (no se crea un movimiento de
    cantidad 0 porque violaría la regla `cantidad > 0`).
    """
    if not motivo.strip():
        raise ValueError("El motivo es obligatorio.")
    if stock_nuevo < 0:
        raise ValueError("El stock no puede ser negativo.")

    producto = _bloquear_producto(negocio, producto)

    if producto.pieza_unica and stock_nuevo not in (0, 1):
        raise PiezaUnicaError(
            "Una pieza única solo puede tener 0 o 1 unidades."
        )

    anterior = producto.stock
    if stock_nuevo == anterior:
        return None

    producto.stock = stock_nuevo
    producto.ultimo_movimiento = timezone.now()
    producto.save(update_fields=["stock", "ultimo_movimiento"])

    return Movimiento.objects.create(
        negocio=negocio,
        producto=producto,
        tipo="ajuste",
        cantidad=abs(stock_nuevo - anterior),
        motivo=motivo,
        referencia=f"{anterior}->{stock_nuevo}",
        usuario=usuario,
    )