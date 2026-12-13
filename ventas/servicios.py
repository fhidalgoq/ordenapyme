"""Servicios de venta (plan.md §8.2).

Las reglas de venta viven acá, no en las vistas (AGENTS.md §6): el folio se
genera con bloqueo del negocio (RN-04), la venta descuenta stock y crea
movimientos en una sola transacción (RN-03) y la anulación repone sin borrar
(RN-05). El costo unitario se copia al ítem al crearlo (RN-17) y toda venta
queda asociada a un usuario (RN-18).
"""

from django.db import IntegrityError, transaction
from django.utils import timezone

from cuentas.models import Negocio
from inventario.excepciones import (
    ErrorDeNegocio,
    PiezaUnicaError,
    ProductoInactivoError,
    StockInsuficiente,
)
from inventario.models import Movimiento, Producto

from .excepciones import CarritoVacio, VentaNoAnulable
from .models import Auditoria, Venta, VentaItem

_MAX_REINTENTOS_FOLIO = 3


def siguiente_folio(negocio: Negocio) -> str:
    """Folio consecutivo por negocio (RN-04).

    Bloquea la fila del negocio para que dos ventas concurrentes no obtengan
    el mismo número; debe llamarse dentro de la transacción de `registrar_venta`.
    El folio se calcula desde el último id, nunca con MAX(folio) sin protección.
    """
    Negocio.objects.select_for_update().get(pk=negocio.pk)
    ultima = Venta.objects.filter(negocio=negocio).order_by("-id").first()
    correlativo = int(ultima.folio.split("-")[1]) + 1 if ultima else 1
    return f"V-{correlativo:06d}"


def _validar_carrito(canal: str, items: list[dict]) -> None:
    """Validaciones previas al inicio de la transacción."""
    if not items:
        raise CarritoVacio("El carrito está vacío: agrega al menos un producto.")
    canales = dict(Venta.CANAL_CHOICES)
    if canal not in canales:
        raise ValueError(f"Canal de venta inválido: {canal!r}.")
    for item in items:
        if item["cantidad"] <= 0:
            raise ValueError("La cantidad debe ser mayor que cero.")


def _agrupar_por_producto(items: list[dict]) -> dict[int, int]:
    """Suma las cantidades por producto (el carrito puede repetir productos)."""
    agrupado: dict[int, int] = {}
    for item in items:
        producto_id = item["producto_id"]
        agrupado[producto_id] = agrupado.get(producto_id, 0) + item["cantidad"]
    return agrupado


def _bloquear_y_validar(negocio: Negocio, agrupado: dict[int, int]) -> dict[int, Producto]:
    """Bloquea los productos en orden de pk (RN-03 / AGENTS.md §6.3) y valida su estado."""
    productos = {
        producto.id: producto
        for producto in Producto.objects.select_for_update()
        .filter(pk__in=agrupado.keys(), negocio=negocio)
        .order_by("pk")
    }
    for producto_id, cantidad in agrupado.items():
        if producto_id not in productos:
            raise ErrorDeNegocio("El producto no pertenece a este negocio.")
        producto = productos[producto_id]
        if not producto.activo:
            raise ProductoInactivoError(
                f"«{producto.nombre}» está inactivo y no se puede vender."
            )
        if producto.pieza_unica and cantidad != 1:
            raise PiezaUnicaError("Una pieza única solo puede venderse de a una unidad.")
        if cantidad > producto.stock:
            raise StockInsuficiente(
                f"No hay stock suficiente de «{producto.nombre}»: "
                f"hay {producto.stock} disponibles y pediste {cantidad}.",
                producto=producto,
                disponible=producto.stock,
                pedido=cantidad,
            )
    return productos


@transaction.atomic
def registrar_venta(*, negocio: Negocio, usuario, canal: str, items: list[dict]) -> Venta:
    """Registra una venta descontando stock y creando movimientos en una sola transacción.

    `items` es una lista de dicts {"producto_id": int, "cantidad": int}; las
    cantidades se agrupan por producto. Si el folio colisiona (unique de
    respaldo), reintenta hasta 3 veces con un folio nuevo (RN-04).
    """
    _validar_carrito(canal, items)
    if usuario is not None and usuario.negocio_id is not None and usuario.negocio_id != negocio.pk:
        raise ErrorDeNegocio("El usuario no pertenece a este negocio.")
    agrupado = _agrupar_por_producto(items)
    productos = _bloquear_y_validar(negocio, agrupado)

    lineas = []
    total = 0
    for producto_id, cantidad in agrupado.items():
        producto = productos[producto_id]
        subtotal = producto.precio_venta * cantidad  # RN-13: pesos enteros
        total += subtotal
        lineas.append((producto, cantidad))

    for intento in range(_MAX_REINTENTOS_FOLIO):
        try:
            with transaction.atomic():  # savepoint: permite reintentar si el folio colisiona
                folio = siguiente_folio(negocio)
                venta = Venta.objects.create(
                    negocio=negocio,
                    folio=folio,
                    canal=canal,
                    usuario=usuario,  # RN-18: toda venta lleva usuario
                    total=total,
                )
                for producto, cantidad in lineas:
                    VentaItem.objects.create(
                        venta=venta,
                        producto=producto,
                        cantidad=cantidad,
                        precio_unitario=producto.precio_venta,
                        costo_unitario=producto.costo,  # RN-17: margen histórico inmutable
                    )
                    producto.stock -= cantidad
                    producto.ultimo_movimiento = timezone.now()
                    producto.save(update_fields=["stock", "ultimo_movimiento"])
                    Movimiento.objects.create(
                        negocio=negocio,
                        producto=producto,
                        tipo="salida",
                        cantidad=cantidad,
                        motivo=f"Venta {folio}",
                        referencia=folio,
                        usuario=usuario,
                    )
                return venta
        except IntegrityError:
            if intento == _MAX_REINTENTOS_FOLIO - 1:
                raise


@transaction.atomic
def anular_venta(*, venta: Venta, usuario) -> Venta:
    """Anula una venta del mismo día y repone el stock sin borrar nada (RN-05).

    Crea movimientos de entrada con referencia al folio original y registra la
    acción en Auditoria. El folio no vuelve a la numeración. Caso especial de
    pieza única: si el producto ya volvió a stock 1 por un reingreso manual,
    no se suma otra unidad ni se crea movimiento; queda constancia en Auditoria.
    """
    if usuario is not None and usuario.negocio_id is not None and usuario.negocio_id != venta.negocio_id:
        raise ErrorDeNegocio("La venta no pertenece a este negocio.")

    if not venta.anulable:
        raise VentaNoAnulable("Solo se pueden anular ventas confirmadas del mismo día.")

    folio = venta.folio
    notas_pieza_unica: dict[str, str] = {}
    for item in venta.items.select_related("producto").order_by("producto_id"):
        producto = Producto.objects.select_for_update().get(pk=item.producto_id)
        if producto.pieza_unica and producto.stock >= 1:
            notas_pieza_unica[str(item.producto_id)] = (
                f"«{producto.nombre}» ya había vuelto a stock; no se repuso."
            )
            continue
        producto.stock += item.cantidad
        producto.ultimo_movimiento = timezone.now()
        producto.save(update_fields=["stock", "ultimo_movimiento"])
        Movimiento.objects.create(
            negocio=venta.negocio,
            producto=producto,
            tipo="entrada",
            cantidad=item.cantidad,
            motivo=f"Anulación {folio}",
            referencia=folio,
            usuario=usuario,
        )

    venta.estado = "anulada"
    venta.save(update_fields=["estado"])
    Auditoria.objects.create(
        usuario=usuario,
        accion="anular_venta",
        entidad="venta",
        entidad_id=venta.pk,
        datos=notas_pieza_unica or None,
    )
    return venta