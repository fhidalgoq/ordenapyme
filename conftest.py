"""Fixtures y factories compartidas por los tests (AGENTS.md §4.5).

Cada test crea sus propios datos; nunca se usan datos reales de personas.
"""

import itertools

import pytest

from cuentas.models import Negocio, Usuario
from inventario.models import Producto

_contador = itertools.count(1)


@pytest.fixture
def negocio_factory():
    """Crea negocios con token único automático."""

    def _crear(**kwargs):
        n = next(_contador)
        kwargs.setdefault("nombre", f"Negocio de prueba {n}")
        kwargs.setdefault("token", f"negocio-de-prueba-{n}")
        return Negocio.objects.create(**kwargs)

    return _crear


@pytest.fixture
def negocio(negocio_factory):
    return negocio_factory()


@pytest.fixture
def otro_negocio(negocio_factory):
    """Un segundo negocio, distinto del fixture `negocio`."""
    return negocio_factory()


@pytest.fixture
def usuario_admin(negocio):
    """Usuario administrador de prueba del negocio `negocio`."""
    n = next(_contador)
    return Usuario.objects.create_user(
        email=f"admin{n}@prueba.cl",
        nombre=f"Admin de prueba {n}",
        password="PruebaLocal-2026",
        negocio=negocio,
        rol="admin",
    )


@pytest.fixture
def producto_factory(negocio):
    """Crea productos de prueba; por defecto pertenecen al negocio `negocio`."""

    def _crear(**kwargs):
        n = next(_contador)
        kwargs.setdefault("negocio", negocio)
        kwargs.setdefault("nombre", f"Producto de prueba {n}")
        kwargs.setdefault("sku", f"SKU-{n:04d}")
        kwargs.setdefault("precio_venta", 10_000)
        return Producto.objects.create(**kwargs)

    return _crear