"""Tests de los servicios de venta (plan.md §11: T-07 a T-13, T-20 y T-21).

Cada test crea sus propios datos con las fixtures del conftest raíz.
"""

import threading
from datetime import timedelta

import pytest
from django.db import IntegrityError, connection, transaction
from django.utils import timezone

from cuentas.models import Usuario
from inventario.excepciones import (
    ErrorDeNegocio,
    PiezaUnicaError,
    ProductoInactivoError,
    StockInsuficiente,
)
from inventario.models import Movimiento, Producto
from ventas.excepciones import CarritoVacio, VentaNoAnulable
from ventas.models import Auditoria, Venta
from ventas.servicios import anular_venta, registrar_venta


def _items(producto, cantidad=1):
    return [{"producto_id": producto.id, "cantidad": cantidad}]


# --- T-07 ---------------------------------------------------------------

@pytest.mark.django_db
def test_venta_calcula_total_y_descuenta_stock(negocio, usuario_admin, producto_factory):
    a = producto_factory(stock=5)
    b = producto_factory(stock=2, precio_venta=3_500)

    venta = registrar_venta(
        negocio=negocio,
        usuario=usuario_admin,
        canal="tienda",
        items=[{"producto_id": a.id, "cantidad": 2}, {"producto_id": b.id, "cantidad": 1}],
    )

    assert venta.total == 2 * 10_000 + 3_500
    assert venta.items.count() == 2
    a.refresh_from_db()
    b.refresh_from_db()
    assert a.stock == 3
    assert b.stock == 1
    assert Movimiento.objects.filter(tipo="salida", referencia=venta.folio).count() == 2


# --- T-08 ---------------------------------------------------------------

@pytest.mark.django_db
def test_venta_con_un_item_sin_stock_no_guarda_nada(negocio, usuario_admin, producto_factory):
    con_stock = producto_factory(stock=5)
    sin_stock = producto_factory(stock=0)

    with pytest.raises(StockInsuficiente):
        registrar_venta(
            negocio=negocio,
            usuario=usuario_admin,
            canal="tienda",
            items=[{"producto_id": con_stock.id, "cantidad": 1}, {"producto_id": sin_stock.id, "cantidad": 2}],
        )

    assert Venta.objects.count() == 0
    con_stock.refresh_from_db()
    assert con_stock.stock == 5
    assert Movimiento.objects.count() == 0


# --- T-09 ---------------------------------------------------------------

@pytest.mark.django_db
def test_venta_de_pieza_unica_cantidad_dos_falla(negocio, usuario_admin, producto_factory):
    pieza = producto_factory(stock=1, pieza_unica=True)

    with pytest.raises(PiezaUnicaError):
        registrar_venta(
            negocio=negocio,
            usuario=usuario_admin,
            canal="tienda",
            items=_items(pieza, cantidad=2),
        )

    assert Venta.objects.count() == 0
    pieza.refresh_from_db()
    assert pieza.stock == 1


# --- T-10 ---------------------------------------------------------------

@pytest.mark.django_db
def test_folio_es_consecutivo_y_unico(negocio, usuario_admin, producto_factory):
    producto = producto_factory(stock=10)

    primera = registrar_venta(
        negocio=negocio, usuario=usuario_admin, canal="tienda", items=_items(producto)
    )
    segunda = registrar_venta(
        negocio=negocio, usuario=usuario_admin, canal="tienda", items=_items(producto)
    )

    assert primera.folio == "V-000001"
    assert segunda.folio == "V-000002"

    # El unique (negocio, folio) de respaldo también protege fuera del servicio.
    with pytest.raises(IntegrityError):
        with transaction.atomic():
            Venta.objects.create(
                negocio=negocio, folio=primera.folio, canal="tienda", usuario=usuario_admin
            )


# --- T-11 ---------------------------------------------------------------

@pytest.mark.skipif(
    connection.vendor != "postgresql",
    reason=(
        "T-11 requiere PostgreSQL real: SQLite ignora select_for_update() y no "
        "permite probar concurrencia entre conexiones."
    ),
)
@pytest.mark.django_db(transaction=True)
def test_dos_ventas_simultaneas_de_la_misma_pieza_unica(negocio, usuario_admin, producto_factory):
    pieza = producto_factory(stock=1, pieza_unica=True)
    resultados = []

    def vender():
        try:
            registrar_venta(
                negocio=negocio,
                usuario=usuario_admin,
                canal="tienda",
                items=_items(pieza),
            )
            resultados.append("ok")
        except StockInsuficiente:
            resultados.append("rechazada")
        finally:
            connection.close()

    hilos = [threading.Thread(target=vender) for _ in range(2)]
    for hilo in hilos:
        hilo.start()
    for hilo in hilos:
        hilo.join()

    assert sorted(resultados) == ["ok", "rechazada"]
    pieza.refresh_from_db()
    assert pieza.stock == 0


# --- T-12 ---------------------------------------------------------------

@pytest.mark.django_db
def test_anular_venta_repone_stock_y_no_borra(negocio, usuario_admin, producto_factory):
    producto = producto_factory(stock=5)
    venta = registrar_venta(
        negocio=negocio, usuario=usuario_admin, canal="tienda", items=_items(producto, cantidad=2)
    )

    anular_venta(venta=venta, usuario=usuario_admin)

    venta.refresh_from_db()
    assert venta.estado == "anulada"
    # No se borra: la venta y sus ítems siguen en la base.
    assert Venta.objects.filter(pk=venta.pk).exists()
    assert venta.items.count() == 1

    producto.refresh_from_db()
    assert producto.stock == 5

    entrada = Movimiento.objects.get(tipo="entrada", referencia=venta.folio)
    assert entrada.cantidad == 2
    assert entrada.motivo == f"Anulación {venta.folio}"
    assert Auditoria.objects.filter(accion="anular_venta").count() == 1


# --- T-13 ---------------------------------------------------------------

@pytest.mark.django_db
def test_anular_venta_de_dia_anterior_falla(negocio, usuario_admin, producto_factory):
    producto = producto_factory(stock=5)
    venta = registrar_venta(
        negocio=negocio, usuario=usuario_admin, canal="tienda", items=_items(producto, cantidad=2)
    )

    ayer = timezone.localtime() - timedelta(days=1)
    Venta.objects.filter(pk=venta.pk).update(fecha=ayer)
    venta.refresh_from_db()

    with pytest.raises(VentaNoAnulable):
        anular_venta(venta=venta, usuario=usuario_admin)

    venta.refresh_from_db()
    assert venta.estado == "confirmada"
    producto.refresh_from_db()
    assert producto.stock == 3


# --- T-20 ---------------------------------------------------------------

@pytest.mark.django_db
def test_margen_historico_no_cambia_al_subir_costo(negocio, usuario_admin, producto_factory):
    producto = producto_factory(stock=5, costo=4_000)
    venta = registrar_venta(
        negocio=negocio, usuario=usuario_admin, canal="tienda", items=_items(producto)
    )

    Producto.objects.filter(pk=producto.pk).update(costo=9_000)

    item = venta.items.get()
    assert item.costo_unitario == 4_000  # RN-17: el costo se copió al vender
    margen_historico = (item.precio_unitario - item.costo_unitario) * item.cantidad
    assert margen_historico == 6_000


# --- T-21 ---------------------------------------------------------------

@pytest.mark.django_db
def test_venta_sin_usuario_no_es_posible(negocio, producto_factory):
    with pytest.raises(IntegrityError):
        with transaction.atomic():
            Venta.objects.create(negocio=negocio, folio="V-999999", canal="tienda")


# --- Cobertura extra de validaciones y casos especiales ------------------

@pytest.mark.django_db
def test_carrito_vacio_falla(negocio, usuario_admin):
    with pytest.raises(CarritoVacio):
        registrar_venta(
            negocio=negocio, usuario=usuario_admin, canal="tienda", items=[]
        )


@pytest.mark.django_db
def test_canal_invalido_falla(negocio, usuario_admin, producto_factory):
    producto = producto_factory(stock=1)
    with pytest.raises(ValueError):
        registrar_venta(
            negocio=negocio,
            usuario=usuario_admin,
            canal="correo",  # no está en Venta.CANAL_CHOICES
            items=_items(producto),
        )


@pytest.mark.django_db
def test_cantidad_no_positiva_falla(negocio, usuario_admin, producto_factory):
    producto = producto_factory(stock=1)
    with pytest.raises(ValueError):
        registrar_venta(
            negocio=negocio,
            usuario=usuario_admin,
            canal="tienda",
            items=_items(producto, cantidad=0),
        )


@pytest.mark.django_db
def test_producto_de_otro_negocio_falla(negocio, otro_negocio, usuario_admin, producto_factory):
    ajeno = producto_factory(negocio=otro_negocio, stock=5)

    with pytest.raises(ErrorDeNegocio):
        registrar_venta(
            negocio=negocio,
            usuario=usuario_admin,
            canal="tienda",
            items=_items(ajeno),
        )

    assert Venta.objects.count() == 0


@pytest.mark.django_db
def test_producto_inactivo_no_se_vende(negocio, usuario_admin, producto_factory):
    inactivo = producto_factory(stock=5, activo=False)

    with pytest.raises(ProductoInactivoError):
        registrar_venta(
            negocio=negocio,
            usuario=usuario_admin,
            canal="tienda",
            items=_items(inactivo),
        )

    assert Venta.objects.count() == 0


@pytest.mark.django_db
def test_cantidades_repetidas_se_agrupan(negocio, usuario_admin, producto_factory):
    producto = producto_factory(stock=10)

    venta = registrar_venta(
        negocio=negocio,
        usuario=usuario_admin,
        canal="tienda",
        items=[{"producto_id": producto.id, "cantidad": 2}, {"producto_id": producto.id, "cantidad": 3}],
    )

    assert venta.items.count() == 1
    item = venta.items.get()
    assert item.cantidad == 5
    assert venta.total == 5 * 10_000
    producto.refresh_from_db()
    assert producto.stock == 5


@pytest.mark.django_db
def test_anular_venta_ya_anulada_falla(negocio, usuario_admin, producto_factory):
    producto = producto_factory(stock=5)
    venta = registrar_venta(
        negocio=negocio, usuario=usuario_admin, canal="tienda", items=_items(producto)
    )

    anular_venta(venta=venta, usuario=usuario_admin)

    with pytest.raises(VentaNoAnulable):
        anular_venta(venta=venta, usuario=usuario_admin)


@pytest.mark.django_db
def test_anular_pieza_unica_ya_reingresada_no_duplica_stock(negocio, usuario_admin, producto_factory):
    pieza = producto_factory(stock=1, pieza_unica=True)
    venta = registrar_venta(
        negocio=negocio, usuario=usuario_admin, canal="tienda", items=_items(pieza)
    )

    # Reingreso manual posterior a la venta: la pieza ya volvió a stock 1.
    Producto.objects.filter(pk=pieza.pk).update(stock=1)

    anular_venta(venta=venta, usuario=usuario_admin)

    pieza.refresh_from_db()
    assert pieza.stock == 1  # no se suma otra unidad
    assert Movimiento.objects.filter(tipo="entrada", referencia=venta.folio).count() == 0

    auditoria = Auditoria.objects.get(accion="anular_venta")
    assert str(pieza.pk) in (auditoria.datos or {})


@pytest.mark.django_db
def test_anular_pieza_unica_sin_reingreso_repone(negocio, usuario_admin, producto_factory):
    pieza = producto_factory(stock=1, pieza_unica=True)
    venta = registrar_venta(
        negocio=negocio, usuario=usuario_admin, canal="tienda", items=_items(pieza)
    )

    anular_venta(venta=venta, usuario=usuario_admin)

    pieza.refresh_from_db()
    assert pieza.stock == 1
    entrada = Movimiento.objects.get(tipo="entrada", referencia=venta.folio)
    assert entrada.cantidad == 1


# --- F10: pertenencia al negocio en los servicios -----------------------

@pytest.mark.django_db
def test_registrar_venta_rechaza_usuario_de_otro_negocio(
    negocio, otro_negocio, usuario_admin, producto_factory
):
    vendedor_ajeno = Usuario.objects.create_user(
        email="ajeno@prueba.cl",
        nombre="Vendedor ajeno",
        password="PruebaLocal-2026",
        negocio=otro_negocio,
        rol="vendedor",
    )
    producto = producto_factory(stock=5)

    with pytest.raises(ErrorDeNegocio, match="no pertenece a este negocio"):
        registrar_venta(
            negocio=negocio,
            usuario=vendedor_ajeno,
            canal="tienda",
            items=_items(producto),
        )

    producto.refresh_from_db()
    assert producto.stock == 5
    assert Venta.objects.count() == 0


@pytest.mark.django_db
def test_anular_venta_rechaza_usuario_de_otro_negocio(
    negocio, otro_negocio, usuario_admin, producto_factory
):
    vendedor_ajeno = Usuario.objects.create_user(
        email="ajeno2@prueba.cl",
        nombre="Vendedor ajeno 2",
        password="PruebaLocal-2026",
        negocio=otro_negocio,
        rol="vendedor",
    )
    producto = producto_factory(stock=5)
    venta = registrar_venta(
        negocio=negocio, usuario=usuario_admin, canal="tienda", items=_items(producto)
    )

    with pytest.raises(ErrorDeNegocio, match="no pertenece a este negocio"):
        anular_venta(venta=venta, usuario=vendedor_ajeno)

    venta.refresh_from_db()
    assert venta.estado == "confirmada"
    producto.refresh_from_db()
    assert producto.stock == 4