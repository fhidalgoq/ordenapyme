"""Tests de los servicios de inventario (plan.md §11: T-04, T-05, T-06, T-14)."""

import pytest
from django.core.exceptions import ValidationError

from inventario.excepciones import ErrorDeNegocio, PiezaUnicaError, StockInsuficiente
from inventario.models import Movimiento
from inventario.servicios import ajustar_stock, registrar_entrada, registrar_salida


@pytest.mark.django_db
def test_pieza_unica_no_admite_stock_mayor_a_uno(producto_factory, usuario_admin):
    """T-04 · RN-01: pieza única nunca supera 1 unidad (modelo y servicio)."""
    producto = producto_factory(pieza_unica=True)

    # En el modelo: clean() rechaza stock > 1.
    producto.stock = 2
    with pytest.raises(ValidationError):
        producto.clean()

    # En el servicio: ajustar a 2 unidades falla.
    with pytest.raises(PiezaUnicaError):
        ajustar_stock(
            negocio=producto.negocio,
            producto=producto,
            stock_nuevo=2,
            motivo="Corrección de inventario",
            usuario=usuario_admin,
        )

    # En el servicio: si ya está en stock (1), no se puede ingresar otra unidad.
    producto.refresh_from_db()
    producto.stock = 1
    producto.save(update_fields=["stock"])
    with pytest.raises(ErrorDeNegocio, match="ya está en stock"):
        registrar_entrada(
            negocio=producto.negocio,
            producto=producto,
            cantidad=1,
            motivo="Compra",
            usuario=usuario_admin,
        )


@pytest.mark.django_db
def test_entrada_crea_movimiento_y_suma_stock(producto_factory, usuario_admin):
    """T-05 · RN-02/RN-18: la entrada suma stock y deja movimiento con costo."""
    producto = producto_factory(stock=0)

    movimiento = registrar_entrada(
        negocio=producto.negocio,
        producto=producto,
        cantidad=3,
        costo_unitario=4500,
        motivo="Compra a proveedor",
        usuario=usuario_admin,
    )

    producto.refresh_from_db()
    assert producto.stock == 3
    assert producto.costo == 4500
    assert movimiento.tipo == "entrada"
    assert movimiento.cantidad == 3
    assert movimiento.costo_unitario == 4500
    assert movimiento.usuario == usuario_admin
    assert producto.movimientos.count() == 1


@pytest.mark.django_db
def test_salida_mayor_al_stock_falla_y_no_crea_movimiento(producto_factory, usuario_admin):
    """T-06 · RN-02: ninguna operación deja stock negativo."""
    producto = producto_factory(stock=3)

    with pytest.raises(StockInsuficiente):
        registrar_salida(
            negocio=producto.negocio,
            producto=producto,
            cantidad=5,
            motivo="Merma",
            usuario=usuario_admin,
        )

    producto.refresh_from_db()
    assert producto.stock == 3
    assert producto.movimientos.count() == 0


@pytest.mark.django_db
def test_servicio_rechaza_producto_de_otro_negocio(producto_factory, negocio, otro_negocio, usuario_admin):
    """RN-07: el servicio verifica pertenencia al negocio."""
    producto = producto_factory()  # pertenece a `negocio`

    with pytest.raises(ErrorDeNegocio, match="no pertenece"):
        registrar_entrada(
            negocio=otro_negocio,
            producto=producto,
            cantidad=1,
            motivo="Compra",
            usuario=usuario_admin,
        )


@pytest.mark.django_db
def test_servicios_validan_cantidad_y_motivo(producto_factory, usuario_admin):
    """Los tres servicios rechazan cantidad/motivo inválidos."""
    producto = producto_factory(stock=5)

    with pytest.raises(ValueError, match="mayor que cero"):
        registrar_entrada(
            negocio=producto.negocio,
            producto=producto,
            cantidad=0,
            motivo="Compra",
            usuario=usuario_admin,
        )

    with pytest.raises(ValueError, match="motivo es obligatorio"):
        registrar_salida(
            negocio=producto.negocio,
            producto=producto,
            cantidad=1,
            motivo="   ",
            usuario=usuario_admin,
        )

    with pytest.raises(ValueError, match="negativo"):
        ajustar_stock(
            negocio=producto.negocio,
            producto=producto,
            stock_nuevo=-1,
            motivo="Corrección",
            usuario=usuario_admin,
        )


@pytest.mark.django_db
def test_pieza_unica_solo_se_ingresa_y_saca_de_a_una_unidad(producto_factory, usuario_admin):
    """RN-01: pieza única solo admite movimientos de exactamente 1 unidad."""
    producto = producto_factory(pieza_unica=True, stock=0)

    with pytest.raises(PiezaUnicaError):
        registrar_entrada(
            negocio=producto.negocio,
            producto=producto,
            cantidad=2,
            motivo="Compra",
            usuario=usuario_admin,
        )

    producto.refresh_from_db()
    producto.stock = 1
    producto.save(update_fields=["stock"])

    with pytest.raises(PiezaUnicaError):
        registrar_salida(
            negocio=producto.negocio,
            producto=producto,
            cantidad=2,
            motivo="Venta",
            usuario=usuario_admin,
        )

    assert producto.movimientos.count() == 0


@pytest.mark.django_db
def test_ajustar_stock_crea_movimiento_de_ajuste(producto_factory, usuario_admin):
    """El ajuste fija el stock y registra la diferencia; sin cambio no hay movimiento."""
    producto = producto_factory(stock=5)

    movimiento = ajustar_stock(
        negocio=producto.negocio,
        producto=producto,
        stock_nuevo=3,
        motivo="Inventario físico",
        usuario=usuario_admin,
    )

    producto.refresh_from_db()
    assert producto.stock == 3
    assert movimiento.tipo == "ajuste"
    assert movimiento.cantidad == 2
    assert movimiento.referencia == "5->3"

    # Ajustar al mismo valor no crea un segundo movimiento.
    resultado = ajustar_stock(
        negocio=producto.negocio,
        producto=producto,
        stock_nuevo=3,
        motivo="Revisión",
        usuario=usuario_admin,
    )
    assert resultado is None
    assert producto.movimientos.count() == 1


@pytest.mark.django_db
def test_movimiento_no_se_puede_modificar(producto_factory, usuario_admin):
    """T-14 · RN-06: los movimientos son inmutables."""
    producto = producto_factory(stock=2)

    movimiento = registrar_entrada(
        negocio=producto.negocio,
        producto=producto,
        cantidad=1,
        motivo="Compra",
        usuario=usuario_admin,
    )

    movimiento.cantidad = 99
    with pytest.raises(ValueError):
        movimiento.save()

    # El valor original queda intacto en la base.
    assert Movimiento.objects.get(pk=movimiento.pk).cantidad == 1