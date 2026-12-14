"""Tests de las vistas de inventario y configuración (P7).

T-03 (`test_vendedor_no_ve_costos`, RN-08): el vendedor consulta productos
pero no ve costos ni márgenes, ni accede a acciones de admin.
"""

import pytest
from django.contrib.auth import get_user_model

pytestmark = pytest.mark.django_db


@pytest.fixture
def vendedor(negocio):
    Usuario = get_user_model()
    return Usuario.objects.create_user(
        email="vendedor-p7@prueba.cl",
        nombre="Vendedor de Prueba P7",
        password="PruebaLocal-2026",
        negocio=negocio,
        rol="vendedor",
    )


@pytest.fixture
def cliente_vendedor(client, vendedor):
    client.force_login(vendedor)
    return client


@pytest.mark.django_db
def test_vendedor_no_ve_costos(cliente_vendedor, producto_factory):
    """T-03 / RN-08: el vendedor ve la lista y la ficha sin costo ni margen."""
    producto = producto_factory(costo=50_000, precio_venta=120_000)

    # Lista de productos: visible, pero sin columna de costo.
    respuesta = cliente_vendedor.get("/productos/")
    assert respuesta.status_code == 200
    contenido = respuesta.content.decode()
    assert producto.nombre in contenido
    assert "$50.000" not in contenido  # el costo no aparece formateado
    assert "Costo" not in contenido

    # Ficha del producto: visible, pero sin costo ni margen.
    respuesta = cliente_vendedor.get(f"/productos/{producto.pk}/")
    assert respuesta.status_code == 200
    contenido = respuesta.content.decode()
    assert producto.nombre in contenido
    assert "$50.000" not in contenido
    assert "Margen" not in contenido


@pytest.mark.django_db
def test_admin_ve_costos(client, usuario_admin, producto_factory):
    """El administrador sí ve costo y margen en la ficha."""
    client.force_login(usuario_admin)
    producto = producto_factory(costo=50_000, precio_venta=120_000)

    respuesta = client.get(f"/productos/{producto.pk}/")

    assert respuesta.status_code == 200
    contenido = respuesta.content.decode()
    assert "$50.000" in contenido
    assert "Margen" in contenido


@pytest.mark.django_db
def test_vendedor_no_accede_a_acciones_de_admin(cliente_vendedor, producto_factory):
    """RN-08: crear/editar/publicar/estado y configuración dan 403 al vendedor."""
    producto = producto_factory()

    respuesta = cliente_vendedor.get("/productos/nuevo/")
    assert respuesta.status_code == 403
    assert "No tienes permiso para esta acción." in respuesta.content.decode()
    assert cliente_vendedor.get(f"/productos/{producto.pk}/editar/").status_code == 403
    assert (
        cliente_vendedor.post(f"/productos/{producto.pk}/publicar/").status_code == 403
    )
    assert (
        cliente_vendedor.post(f"/productos/{producto.pk}/estado/").status_code == 403
    )
    assert cliente_vendedor.get("/configuracion/").status_code == 403


@pytest.mark.django_db
def test_publicar_y_estado_solo_aceptan_post(client, usuario_admin, producto_factory):
    """Las vistas publicar/estado responden 405 al GET."""
    client.force_login(usuario_admin)
    producto = producto_factory()

    assert (
        client.get(f"/productos/{producto.pk}/publicar/").status_code == 405
    )
    assert (
        client.get(f"/productos/{producto.pk}/estado/").status_code == 405
    )


@pytest.mark.django_db
def test_movimientos_actualizan_stock_y_referencia(client, usuario_admin, producto_factory):
    """Recorrido de alta + entrada + ajuste: el stock queda correcto."""
    client.force_login(usuario_admin)
    producto = producto_factory(stock=10)

    respuesta = client.post(
        f"/productos/{producto.pk}/entrada/",
        {"cantidad": 5, "motivo": "Reposición"},
    )
    assert respuesta.status_code == 302
    producto.refresh_from_db()
    assert producto.stock == 15

    respuesta = client.post(
        f"/productos/{producto.pk}/ajuste/",
        {"stock_nuevo": 12, "motivo": "Inventario físico"},
    )
    assert respuesta.status_code == 302
    producto.refresh_from_db()
    assert producto.stock == 12

    movimientos = producto.movimientos.order_by("pk")
    assert movimientos.count() == 2
    ajuste = movimientos.last()
    assert ajuste.tipo == "ajuste"
    assert ajuste.referencia == "15->12"


@pytest.mark.django_db
def test_salida_insuficiente_muestra_error(client, usuario_admin, producto_factory):
    """El mensaje exacto de stock insuficiente se muestra y no hay movimiento."""
    client.force_login(usuario_admin)
    producto = producto_factory(stock=3)

    respuesta = client.post(
        f"/productos/{producto.pk}/salida/",
        {"cantidad": 5, "motivo": "Venta"},
        follow=True,
    )

    assert respuesta.status_code == 200
    contenido = respuesta.content.decode()
    assert "No puedes sacar 5 unidades: hay 3 disponibles." in contenido
    producto.refresh_from_db()
    assert producto.stock == 3
    assert producto.movimientos.count() == 0


@pytest.mark.django_db
def test_producto_de_otro_negocio_da_404(client, usuario_admin, otro_negocio):
    """La escritura verifica pertenencia al negocio: 404 si no es del negocio."""
    from inventario.models import Producto

    client.force_login(usuario_admin)
    ajeno = Producto.objects.create(
        negocio=otro_negocio, nombre="Ajeno", sku="AJENO-1", precio_venta=5_000
    )

    assert client.get(f"/productos/{ajeno.pk}/").status_code == 404
    assert (
        client.post(f"/productos/{ajeno.pk}/entrada/", {"cantidad": 1, "motivo": "X"}).status_code
        == 404
    )


@pytest.mark.django_db
def test_configuracion_crea_vendedor(client, usuario_admin):
    """El formulario de configuración crea un vendedor del negocio."""
    client.force_login(usuario_admin)

    respuesta = client.post(
        "/configuracion/",
        {
            "accion": "crear_vendedor",
            "email": "nuevo-vendedor@prueba.cl",
            "nombre": "Nuevo Vendedor",
            "password": "Temporal-2026!",
        },
    )

    assert respuesta.status_code == 302
    Usuario = get_user_model()
    nuevo = Usuario.objects.get(email="nuevo-vendedor@prueba.cl")
    assert nuevo.rol == "vendedor"
    assert nuevo.negocio_id == usuario_admin.negocio_id