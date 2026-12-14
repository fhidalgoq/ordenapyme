"""Tests de las consultas del tablero (T-17 y T-18, plan.md §11).

Cada test crea sus propios datos; nunca se usan datos reales de personas.
"""

import itertools
from datetime import timedelta

import pytest
from django.utils import timezone

from ventas.models import Venta, VentaItem

from tablero.servicios import alertas_stock_bajo, stock_muerto

_contador_folio = itertools.count(1)


def _crear_venta(negocio, usuario, producto=None, cantidad=1, dias_atras=0):
    """Crea una venta confirmada; `dias_atras` ajusta su fecha hacia atrás.

    `Venta.fecha` es `auto_now_add`, por eso la fecha antigua se fija con
    un `.update()` posterior (no dispara señales ni recalcula nada).
    """
    n = next(_contador_folio)
    venta = Venta.objects.create(
        negocio=negocio,
        folio=f"V-{n:06d}",
        canal="tienda",
        total=cantidad * 10_000 if producto else 0,
        usuario=usuario,
    )
    if dias_atras:
        fecha = timezone.now() - timedelta(days=dias_atras)
        Venta.objects.filter(pk=venta.pk).update(fecha=fecha)
    if producto is not None:
        VentaItem.objects.create(
            venta=venta,
            producto=producto,
            cantidad=cantidad,
            precio_unitario=10_000,
            costo_unitario=5_000,
        )
    return venta


@pytest.mark.django_db
def test_alertas_stock_bajo_incluye_solo_activos_no_unica(negocio, producto_factory):
    """T-17: stock bajo incluye activos en/bajo el mínimo; excluye inactivos,
    piezas únicas y productos sin mínimo definido."""
    # Incluido: activo con stock igual al mínimo.
    incluido = producto_factory(stock=3, stock_minimo=3)
    # Incluido: activo por debajo del mínimo.
    tambien_incluido = producto_factory(stock=1, stock_minimo=5)

    # Excluido: inactivo aunque esté bajo el mínimo.
    producto_factory(activo=False, stock=0, stock_minimo=2)
    # Excluido: pieza única (aunque tenga mínimo).
    producto_factory(pieza_unica=True, stock=1, stock_minimo=5)
    # Excluido: sin mínimo definido.
    producto_factory(stock=0, stock_minimo=0)

    resultado = list(alertas_stock_bajo(negocio))
    assert incluido in resultado
    assert tambien_incluido in resultado
    assert len(resultado) == 2


@pytest.mark.django_db
def test_alertas_stock_bajo_no_cruza_negocios(negocio, otro_negocio, producto_factory):
    """RN-07: el filtro por negocio se respeta en las alertas."""
    propio = producto_factory(stock=1, stock_minimo=5)  # del negocio `negocio`
    ajeno = producto_factory(negocio=otro_negocio, stock=1, stock_minimo=5)

    assert list(alertas_stock_bajo(negocio)) == [propio]
    assert list(alertas_stock_bajo(otro_negocio)) == [ajeno]


@pytest.mark.django_db
def test_stock_muerto_usa_60_dias(negocio, usuario_admin, producto_factory):
    """T-18: muerto = activo con stock y sin ventas confirmadas en 60 días."""
    vendido_reciente = producto_factory(stock=5)
    _crear_venta(
        negocio, usuario_admin, producto=vendido_reciente, dias_atras=30
    )

    vendido_antiguo = producto_factory(stock=5)
    _crear_venta(negocio, usuario_admin, producto=vendido_antiguo, dias_atras=90)

    nunca_vendido = producto_factory(stock=2)
    sin_stock = producto_factory(stock=0)

    resultado = list(stock_muerto(negocio))
    assert vendido_reciente not in resultado  # vendió hace 30 días
    assert vendido_antiguo in resultado  # su última venta fue hace 90 días
    assert nunca_vendido in resultado  # nunca se ha vendido y tiene stock
    assert sin_stock not in resultado  # no hay capital inmovilizado


@pytest.mark.django_db
def test_stock_muerto_excluye_ventas_anuladas(negocio, usuario_admin, producto_factory):
    """Una venta anulada no cuenta como movimiento para las alertas."""
    producto = producto_factory(stock=3)
    venta = _crear_venta(
        negocio, usuario_admin, producto=producto, dias_atras=10
    )
    Venta.objects.filter(pk=venta.pk).update(estado="anulada")

    assert producto in list(stock_muerto(negocio))


@pytest.mark.django_db
def test_stock_muerto_no_cruza_negocios(negocio, otro_negocio, usuario_admin, producto_factory):
    """RN-07: una venta del negocio `otro_negocio` no 'revive' productos aquí."""
    producto = producto_factory(stock=3)  # del negocio `negocio`
    _crear_venta(otro_negocio, usuario_admin, producto=producto, dias_atras=5)

    assert producto in list(stock_muerto(negocio))