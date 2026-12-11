"""T-16 (RN-07): el filtro por negocio en las consultas de productos.

plan.md §3 RN-07 y §11 T-16: toda consulta de datos de negocio se filtra
por `negocio_id` vía `ParaNegocio` / `del_negocio`.
"""

import pytest

from inventario.models import Producto


@pytest.mark.django_db
def test_productos_se_filtran_por_negocio(negocio, otro_negocio, producto_factory):
    """Los productos de un negocio no aparecen en las consultas del otro."""
    producto_a = producto_factory(sku="A-001")
    producto_b = producto_factory(negocio=otro_negocio, sku="B-001")

    # El manager base (uso interno) ve todo.
    assert Producto.objects.count() == 2

    # Consultas filtradas por negocio: solo lo propio de cada uno.
    qs_a = Producto.objects.del_negocio(negocio)
    qs_b = Producto.objects.del_negocio(otro_negocio)
    assert list(qs_a) == [producto_a]
    assert list(qs_b) == [producto_b]

    # Ningún negocio ve los productos del otro, ni por sku compartido.
    producto_c = producto_factory(negocio=otro_negocio, sku="A-001")  # mismo sku, otro negocio
    qs_a = Producto.objects.del_negocio(negocio)
    assert producto_c not in qs_a
    assert qs_a.count() == 1

    # El filtro también funciona con búsquedas encadenadas.
    assert list(Producto.objects.del_negocio(negocio).filter(activo=True)) == [producto_a]