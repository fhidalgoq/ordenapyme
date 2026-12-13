"""El admin registra todos los modelos (plan.md §5.2)."""

import pytest
from django.contrib import admin
from django.test import RequestFactory

from cuentas.models import Negocio, Usuario
from inventario.models import Categoria, Movimiento, Producto, Proveedor
from ventas.models import Auditoria, Venta, VentaItem

MODELOS = [
    Negocio,
    Usuario,
    Categoria,
    Proveedor,
    Producto,
    Movimiento,
    Venta,
    VentaItem,
    Auditoria,
]

SOLO_LECTURA = [Movimiento, Venta, VentaItem, Auditoria]


@pytest.mark.parametrize("modelo", MODELOS)
def test_modelo_registrado_en_admin(modelo):
    assert admin.site.is_registered(modelo)


@pytest.mark.django_db
@pytest.mark.parametrize("modelo", SOLO_LECTURA)
def test_modelo_solo_lectura_en_admin(modelo, usuario_admin):
    usuario_admin.is_staff = True
    usuario_admin.is_superuser = True
    usuario_admin.save(update_fields=["is_staff", "is_superuser"])

    request = RequestFactory().get("/admin/")
    request.user = usuario_admin

    modelo_admin = admin.site._registry[modelo]
    assert modelo_admin.has_add_permission(request) is False
    assert modelo_admin.has_change_permission(request) is False
    assert modelo_admin.has_delete_permission(request) is False