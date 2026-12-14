"""Consultas del tablero y las alertas (plan.md §8.3).

Todas las consultas filtran por negocio explícito (RN-07) y solo cuentan
ventas en estado "confirmada".
"""

from datetime import timedelta

from django.db.models import F, Max, QuerySet, Sum
from django.utils import timezone

from inventario.models import Producto
from ventas.models import VentaItem


def _items_del_periodo(negocio, desde, hasta):
    """Ítems de ventas confirmadas del negocio dentro del rango [desde, hasta]."""
    return VentaItem.objects.filter(
        venta__negocio=negocio,
        venta__estado="confirmada",
        venta__fecha__date__gte=desde,
        venta__fecha__date__lte=hasta,
    )


def resumen_periodo(negocio, desde, hasta) -> dict:
    """Cifras del período para las tarjetas del tablero (§7.2).

    Solo cuenta ventas confirmadas. `alertas_abiertas` suma stock bajo y
    sin movimiento (las dos secciones de `/alertas/`).
    """
    cifras = _items_del_periodo(negocio, desde, hasta).aggregate(
        ventas_monto=Sum(F("cantidad") * F("precio_unitario"), default=0),
        margen=Sum(
            F("cantidad") * (F("precio_unitario") - F("costo_unitario")), default=0
        ),
    )
    n_ventas = negocio.ventas.filter(
        estado="confirmada", fecha__date__gte=desde, fecha__date__lte=hasta
    ).count()

    ventas_monto = cifras["ventas_monto"] or 0
    margen = cifras["margen"] or 0
    ticket_promedio = round(ventas_monto / n_ventas) if n_ventas else 0

    return {
        "ventas_monto": ventas_monto,
        "ventas_cantidad": n_ventas,
        "margen": margen,
        "ticket_promedio": ticket_promedio,
        "alertas_abiertas": alertas_stock_bajo(negocio).count() + stock_muerto(negocio).count(),
    }


def top_vendidos(negocio, desde, hasta, limite: int = 10) -> list[dict]:
    """Productos más vendidos del período, por unidades (máximo `limite`)."""
    filas = (
        _items_del_periodo(negocio, desde, hasta)
        .values("producto_id", "producto__nombre")
        .annotate(
            unidades=Sum("cantidad"),
            monto=Sum(F("cantidad") * F("precio_unitario")),
        )
        .order_by("-unidades", "producto__nombre")[:limite]
    )
    return [
        {
            "producto": fila["producto__nombre"],
            "unidades": fila["unidades"],
            "monto": fila["monto"],
        }
        for fila in filas
    ]


def rotacion_por_categoria(negocio, desde, hasta) -> list[dict]:
    """Unidades vendidas por categoría y su porcentaje del total del período."""
    filas = (
        _items_del_periodo(negocio, desde, hasta)
        .values("producto__categoria__nombre")
        .annotate(unidades=Sum("cantidad"))
        .order_by("-unidades")
    )
    total = sum(fila["unidades"] for fila in filas)
    resultado = []
    for fila in filas:
        categoria = fila["producto__categoria__nombre"] or "Sin categoría"
        porcentaje = round(fila["unidades"] * 100 / total, 1) if total else 0.0
        resultado.append(
            {
                "categoria": categoria,
                "unidades": fila["unidades"],
                "porcentaje": porcentaje,
            }
        )
    return resultado


def alertas_stock_bajo(negocio) -> QuerySet[Producto]:
    """Productos activos en o bajo su stock mínimo (RN-10).

    Excluye piezas únicas y productos sin mínimo definido.
    """
    return (
        Producto.objects.filter(
            negocio=negocio,
            activo=True,
            pieza_unica=False,
            stock_minimo__gt=0,
            stock__lte=F("stock_minimo"),
        )
        .order_by("nombre")
    )


def stock_muerto(negocio, dias: int = 60) -> QuerySet[Producto]:
    """Productos activos con stock que no se han vendido en `dias` días (RN-11).

    El capital inmovilizado de cada uno es `costo × stock`; lo calcula quien
    presenta la lista, porque depende del rol del usuario.
    """
    desde = timezone.now() - timedelta(days=dias)
    vendidos_recientes = VentaItem.objects.filter(
        venta__negocio=negocio,
        venta__estado="confirmada",
        venta__fecha__gte=desde,
    ).values("producto_id")
    return (
        Producto.objects.filter(negocio=negocio, activo=True, stock__gt=0)
        .exclude(pk__in=vendidos_recientes)
        .order_by("-costo", "nombre")
    )


def ultima_venta_por_producto(negocio) -> dict:
    """Mapa `producto_id → fecha` de la última venta confirmada (solo lectura)."""
    filas = (
        VentaItem.objects.filter(venta__negocio=negocio, venta__estado="confirmada")
        .values("producto_id")
        .annotate(ultima=Max("venta__fecha"))
    )
    return {fila["producto_id"]: fila["ultima"] for fila in filas}


def dias_sin_venta(producto: Producto, ultimas_ventas: dict) -> int:
    """Días desde la última venta confirmada; si nunca se vendió, desde su creación."""
    referencia = ultimas_ventas.get(producto.pk) or producto.creado_en
    return max((timezone.now() - referencia).days, 0)


__all__ = [
    "resumen_periodo",
    "top_vendidos",
    "rotacion_por_categoria",
    "alertas_stock_bajo",
    "stock_muerto",
    "ultima_venta_por_producto",
    "dias_sin_venta",
]