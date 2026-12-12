"""Tests del mixin de rol (plan.md §11: T-03; RN-08).

La vista de producto llega en P7; por ahora se verifica el mecanismo
(`SoloAdminMixin`) que la protegerá, usando `RequestFactory`.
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
def test_t03_vendedor_recibe_403(vendedor):
    """RN-08: un vendedor no accede a vistas de admin → 403 con mensaje."""
    request = RequestFactory().get("/productos/")
    request.user = vendedor

    respuesta = VistaProtegida.as_view()(request)

    assert respuesta.status_code == 403
    assert "No tienes permiso para esta acción." in respuesta.content.decode()


@pytest.mark.django_db
def test_t03b_admin_pasa_el_mixin(usuario_admin):
    """El administrador sí accede a las vistas protegidas."""
    request = RequestFactory().get("/productos/")
    request.user = usuario_admin

    respuesta = VistaProtegida.as_view()(request)

    assert respuesta.status_code == 200