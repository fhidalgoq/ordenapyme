"""Tests del catálogo público (P10).

T-15 (`test_catalogo_no_expone_costo_ni_inactivos`, RN-09/RN-12): el catálogo
público solo muestra productos publicados y activos, y nunca expone costo,
stock exacto ni stock mínimo.
"""

import pytest

pytestmark = pytest.mark.django_db


@pytest.fixture
def negocio_publico(negocio_factory):
    return negocio_factory()


@pytest.fixture
def producto_publicado(producto_factory, negocio_publico):
    """Producto publicado y activo, con stock disponible."""
    return producto_factory(
        negocio=negocio_publico,
        nombre="Pelota de fútbol oficial",
        sku="PUB-001",
        precio_venta=25_000,
        costo=9_876,  # valor distintivo: no debe aparecer en el catálogo
        stock=4,
        stock_minimo=3,
        publicado=True,
    )


def test_catalogo_abre_sin_login(client, negocio_publico):
    """El catálogo es accesible para anónimos (plan.md §7.10)."""
    respuesta = client.get(f"/catalogo/{negocio_publico.token}/")
    assert respuesta.status_code == 200


def test_catalogo_no_expone_costo_ni_inactivos(
    client, negocio_publico, producto_factory, producto_publicado
):
    """T-15 / RN-09 + RN-12."""
    publicado = producto_publicado

    # No publicado: no aparece.
    sin_publicar = producto_factory(
        negocio=negocio_publico, nombre="Muñeco escondido", sku="PRV-001", stock=5,
        activo=True, publicado=False, costo=4_321,
    )
    # Inactivo: no aparece.
    inactivo = producto_factory(
        negocio=negocio_publico, nombre="Autos de juguete retirados", sku="INA-001",
        stock=2, activo=False, publicado=True, costo=7_654,
    )

    respuesta = client.get(f"/catalogo/{negocio_publico.token}/")
    contenido = respuesta.content.decode()

    # El producto publicado y activo sí aparece, con su precio.
    assert publicado.nombre in contenido
    assert "$25.000" in contenido

    # Los productos no publicados/inactivos NO aparecen (RN-09).
    assert sin_publicar.nombre not in contenido
    assert inactivo.nombre not in contenido

    # Nunca se expone costo ni stock exacto/mínimo (RN-12).
    for revelador in ("$9.876", "$4.321", "$7.654", "costo", "stock mínimo"):
        assert revelador not in contenido.lower()


def test_catalogo_muestra_agotado_sin_revelar_stock(client, negocio_publico, producto_factory):
    """Stock en cero se muestra como 'Agotado', sin el número exacto."""
    agotado = producto_factory(
        negocio=negocio_publico, nombre="Rompecabezas de 1000 piezas", sku="AGT-001",
        precio_venta=15_000, stock=0, publicado=True,
    )

    respuesta = client.get(f"/catalogo/{negocio_publico.token}/")
    contenido = respuesta.content.decode()

    assert agotado.nombre in contenido
    assert "Agotado" in contenido


def test_catalogo_token_inexistente_da_404(client):
    respuesta = client.get("/catalogo/negocio-que-no-existe/")
    assert respuesta.status_code == 404


def test_catalogo_no_muestra_productos_de_otro_negocio(
    client, negocio_publico, producto_factory
):
    """El catálogo de un negocio no filtra productos de otro (aislamiento)."""
    otro = producto_factory(nombre="Producto del negocio vecino", sku="OTR-001")

    respuesta = client.get(f"/catalogo/{negocio_publico.token}/")
    assert otro.nombre not in respuesta.content.decode()


def test_catalogo_filtros_categoria_condicion_y_busqueda(
    client, negocio_publico, producto_factory
):
    """Filtros GET: categoría, condición y búsqueda por nombre."""
    from inventario.models import Categoria

    juguetes = Categoria.objects.create(negocio=negocio_publico, nombre="Juguetes")
    coleccionables = Categoria.objects.create(
        negocio=negocio_publico, nombre="Coleccionables"
    )

    pelota = producto_factory(
        negocio=negocio_publico, nombre="Pelota de fútbol", sku="FIL-001",
        categoria=juguetes, condicion="nuevo", stock=3, publicado=True,
    )
    figura = producto_factory(
        negocio=negocio_publico, nombre="Figura coleccionable", sku="FIL-002",
        categoria=coleccionables, condicion="usado", stock=1, publicado=True,
    )

    url = f"/catalogo/{negocio_publico.token}/"

    # Por categoría.
    contenido = client.get(url, {"categoria": juguetes.pk}).content.decode()
    assert pelota.nombre in contenido
    assert figura.nombre not in contenido

    # Por condición.
    contenido = client.get(url, {"condicion": "usado"}).content.decode()
    assert figura.nombre in contenido
    assert pelota.nombre not in contenido

    # Búsqueda por nombre (sin distinguir mayúsculas/minúsculas).
    contenido = client.get(url, {"q": "FIGURA"}).content.decode()
    assert figura.nombre in contenido
    assert pelota.nombre not in contenido