"""Tests del mixin de rol (RN-08).

Cobertura parcial: comprueba el 403 del mixin. El T-03 completo
(`test_vendedor_no_ve_costos`) se implementa en P7, cuando existan las
vistas de producto.
"""

import pytest
from django.contrib.auth import get_user_model
from django.http import HttpResponse
from django.test import RequestFactory
from django.views.generic import View

from cuentas.mixins import SoloAdminMixin


class VistaProtegida(SoloAdminMixin, View):
    """Vista dummy que hereda el mixin, como lo harán las vistas de P7."""

    def get(self, request, *args, **kwargs):
        return HttpResponse("contenido sensible")


@pytest.fixture
def vendedor(negocio_factory):
    Usuario = get_user_model()
    negocio = negocio_factory()
    return Usuario.objects.create_user(
        email="vendedor@prueba.cl",
        nombre="Vendedor de Prueba",
        password="PruebaLocal-2026",
        negocio=negocio,
        rol="vendedor",
    )


@pytest.mark.django_db
def test_mixin_vendedor_recibe_403(vendedor):
    """RN-08: un vendedor no accede a vistas de admin → 403 con mensaje."""
    request = RequestFactory().get("/productos/")
    request.user = vendedor

    respuesta = VistaProtegida.as_view()(request)

    assert respuesta.status_code == 403
    assert "No tienes permiso para esta acción." in respuesta.content.decode()


@pytest.mark.django_db
def test_mixin_admin_pasa(usuario_admin):
    """El administrador sí accede a las vistas protegidas."""
    request = RequestFactory().get("/productos/")
    request.user = usuario_admin

    respuesta = VistaProtegida.as_view()(request)

    assert respuesta.status_code == 200