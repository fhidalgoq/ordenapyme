"""Vistas del tablero y las alertas (plan.md §7.2 y §7.9).

Las cifras las calculan `tablero/servicios.py`; la vista solo arma el
contexto y resuelve el período elegido por el usuario. El vendedor ve la
misma pantalla pero sin margen ni capital inmovilizado (RN-08).
"""

from datetime import date, timedelta

from django.contrib.auth.decorators import login_required
from django.shortcuts import render
from django.utils import timezone

from . import servicios


def _resolver_periodo(request) -> tuple[str, date, date]:
    """Devuelve `(clave, desde, hasta)` según el selector del tablero.

    Períodos: `mes` (este mes, por defecto), `anterior`, `30d` y `rango`
    libre con los parámetros GET `desde`/`hasta`.
    """
    hoy = timezone.localdate()
    inicio_mes = hoy.replace(day=1)
    periodo = request.GET.get("periodo", "mes")

    if periodo == "anterior":
        fin = inicio_mes - timedelta(days=1)
        return "anterior", fin.replace(day=1), fin
    if periodo == "30d":
        return "30d", hoy - timedelta(days=29), hoy
    if periodo == "rango":
        try:
            desde = date.fromisoformat(request.GET.get("desde", ""))
            hasta = date.fromisoformat(request.GET.get("hasta", ""))
        except ValueError:
            desde, hasta = inicio_mes, hoy
        if desde > hasta:
            desde, hasta = hasta, desde
        return "rango", desde, hasta
    return "mes", inicio_mes, hoy


@login_required
def tablero(request):
    """Tablero principal (`/`): resumen del período y alertas (§7.2)."""
    periodo, desde, hasta = _resolver_periodo(request)
    negocio = request.negocio

    resumen = servicios.resumen_periodo(negocio, desde, hasta)
    top = servicios.top_vendidos(negocio, desde, hasta)
    rotacion = servicios.rotacion_por_categoria(negocio, desde, hasta)

    es_admin = request.user.es_admin
    muertos = list(servicios.stock_muerto(negocio))
    capital_muerto = sum(p.costo * p.stock for p in muertos) if es_admin else None

    return render(
        request,
        "tablero/tablero.html",
        {
            "periodo": periodo,
            "desde": desde,
            "hasta": hasta,
            "resumen": resumen,
            "top_vendidos": top,
            "rotacion": rotacion,
            "stock_muerto_cantidad": len(muertos),
            "capital_muerto": capital_muerto,  # None para el vendedor (RN-08)
            "es_admin": es_admin,
        },
    )


@login_required
def alertas(request):
    """Página de alertas (`/alertas/`): stock bajo y sin movimiento (§7.9)."""
    negocio = request.negocio

    stock_bajo = [
        {
            "producto": producto,
            "sugerido": max(producto.stock_minimo - producto.stock, 1),
        }
        for producto in servicios.alertas_stock_bajo(negocio)
    ]

    ultimas_ventas = servicios.ultima_venta_por_producto(negocio)
    sin_movimiento = []
    capital_inmovilizado = 0
    for producto in servicios.stock_muerto(negocio):
        sin_movimiento.append(
            {
                "producto": producto,
                "dias": servicios.dias_sin_venta(producto, ultimas_ventas),
                "capital": producto.costo * producto.stock,
            }
        )
        capital_inmovilizado += producto.costo * producto.stock

    es_admin = request.user.es_admin
    return render(
        request,
        "tablero/alertas.html",
        {
            "stock_bajo": stock_bajo,
            "sin_movimiento": sin_movimiento,
            # El vendedor no ve el capital inmovilizado (RN-08).
            "capital_inmovilizado": capital_inmovilizado if es_admin else None,
            "es_admin": es_admin,
        },
    )