"""Tests de las vistas de ventas (verificación P8).

Prueba obligatoria: "Una venta de 2 ítems descuenta stock y genera folio".
"""

import json

import pytest

from cuentas.models import Usuario
from inventario.models import Movimiento
from ventas.models import Venta, VentaItem


@pytest.mark.django_db
def test_venta_dos_items_descuenta_stock_y_genera_folio(
    client, usuario_admin, producto_factory
):
    """POST a /ventas/nueva/ con un carrito de 2 ítems: stock baja y hay folio."""
    client.force_login(usuario_admin)
    cliente = client
    producto_a = producto_factory(stock=5, precio_venta=10_000)
    producto_b = producto_factory(stock=3, precio_venta=4_500)

    carrito = [
        {"producto_id": producto_a.pk, "cantidad": 2},
        {"producto_id": producto_b.pk, "cantidad": 1},
    ]
    respuesta = cliente.post(
        "/ventas/nueva/",
        data={"canal": "tienda", "carrito": json.dumps(carrito)},
    )

    # Éxito: redirige al detalle de la venta creada.
    assert respuesta.status_code == 302
    venta = Venta.objects.get(negocio=usuario_admin.negocio)
    assert venta.folio == "V-000001"
    assert venta.estado == "confirmada"
    assert venta.canal == "tienda"
    # Total: 2 × 10.000 + 1 × 4.500 = 24.500 (pesos enteros).
    assert venta.total == 24_500

    producto_a.refresh_from_db()
    producto_b.refresh_from_db()
    assert producto_a.stock == 3
    assert producto_b.stock == 2

    # Cada ítem genera su movimiento de salida con el folio como referencia.
    salidas = Movimiento.objects.filter(
        negocio=usuario_admin.negocio, tipo="salida", referencia=venta.folio
    )
    assert salidas.count() == 2


@pytest.mark.django_db
def test_venta_no_se_registra_con_carrito_invalido(client, usuario_admin):
    """Un carrito con datos corruptos no crea venta y redirige sin error 500."""
    client.force_login(usuario_admin)
    cliente = client

    respuesta = cliente.post(
        "/ventas/nueva/",
        data={"canal": "tienda", "carrito": "{esto no es json"},
    )

    assert respuesta.status_code == 302
    assert Venta.objects.filter(negocio=usuario_admin.negocio).count() == 0


@pytest.mark.django_db
def test_anular_venta_solo_acepta_post_y_reponer_stock(
    client, usuario_admin, producto_factory
):
    """GET a la anulación responde 405; POST repone stock y marca anulada."""
    client.force_login(usuario_admin)
    cliente = client
    producto = producto_factory(stock=5)

    venta = Venta.objects.create(
        negocio=usuario_admin.negocio,
        folio="V-999999",
        canal="tienda",
        total=10_000,
        usuario=usuario_admin,
    )
    VentaItem.objects.create(
        venta=venta, producto=producto, cantidad=2, precio_unitario=5_000
    )

    # GET no cambia nada (§6 regla 5).
    assert cliente.get(f"/ventas/{venta.pk}/anular/").status_code == 405
    producto.refresh_from_db()
    assert producto.stock == 5

    respuesta = cliente.post(f"/ventas/{venta.pk}/anular/")
    assert respuesta.status_code == 302

    venta.refresh_from_db()
    producto.refresh_from_db()
    assert venta.estado == "anulada"
    assert producto.stock == 7


@pytest.mark.django_db
def test_vendedor_no_puede_anular(client, usuario_admin):
    """El vendedor (rol no admin) recibe 403 al intentar anular una venta."""
    vendedor = Usuario.objects.create_user(
        email="vendedor@prueba.cl",
        nombre="Vendedor de prueba",
        password="PruebaLocal-2026",
        negocio=usuario_admin.negocio,
        rol="vendedor",
    )
    venta = Venta.objects.create(
        negocio=usuario_admin.negocio,
        folio="V-888888",
        canal="tienda",
        total=1_000,
        usuario=usuario_admin,
    )

    client.force_login(vendedor)
    assert client.post(f"/ventas/{venta.pk}/anular/").status_code == 403