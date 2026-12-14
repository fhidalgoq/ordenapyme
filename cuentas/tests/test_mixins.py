"""Tests del mixin de rol (RN-08).

El T-03 completo (`test_vendedor_no_ve_costos`) vive en
`inventario/tests/test_vistas.py`, desde P7. Aquí queda la prueba de que el
administrador pasa por el mixin.
"""

import pytest
from django.http import HttpResponse
from django.test import RequestFactory
from django.views.generic import View

from cuentas.mixins import SoloAdminMixin


class VistaProtegida(SoloAdminMixin, View):
    """Vista dummy que hereda el mixin, como lo harán las vistas de P7."""

    def get(self, request, *args, **kwargs):
        return HttpResponse("contenido sensible")


@pytest.mark.django_db
def test_mixin_admin_pasa(usuario_admin):
    """El administrador sí accede a las vistas protegidas."""
    request = RequestFactory().get("/productos/")
    request.user = usuario_admin

    respuesta = VistaProtegida.as_view()(request)

    assert respuesta.status_code == 200