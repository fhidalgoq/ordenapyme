"""Tests de integración para el navbar de navegación principal."""

import pytest
from django.urls import reverse

from cuentas.models import Usuario


@pytest.mark.django_db
def test_anonimo_no_ve_navbar_en_login_ni_catalogo(client, negocio):
    resp_login = client.get(reverse("login"))
    assert resp_login.status_code == 200
    assert 'aria-label="Navegación principal"' not in resp_login.content.decode()

    resp_catalogo = client.get(reverse("catalogo", kwargs={"token": negocio.token}))
    assert resp_catalogo.status_code == 200
    assert 'aria-label="Navegación principal"' not in resp_catalogo.content.decode()


@pytest.mark.django_db
def test_admin_ve_todas_las_rutas_incluida_configuracion(client, usuario_admin):
    client.force_login(usuario_admin)
    resp = client.get(reverse("tablero"))
    html = resp.content.decode()

    assert resp.status_code == 200
    assert 'aria-label="Navegación principal"' in html
    for nombre in ("tablero", "venta_lista", "producto_lista", "movimiento_lista", "alertas", "configuracion"):
        assert f'href="{reverse(nombre)}"' in html
    assert f'href="{reverse("catalogo", kwargs={"token": usuario_admin.negocio.token})}"' in html


@pytest.mark.django_db
def test_vendedor_no_ve_enlace_configuracion(client, negocio):
    vendedor = Usuario.objects.create_user(
        email="vendedor-nav@prueba.cl",
        nombre="Vendedor Navbar",
        password="PruebaLocal-2026",
        negocio=negocio,
        rol="vendedor",
    )
    client.force_login(vendedor)
    resp = client.get(reverse("tablero"))
    html = resp.content.decode()

    assert resp.status_code == 200
    assert f'href="{reverse("venta_lista")}"' in html
    assert f'href="{reverse("producto_lista")}"' in html
    assert f'href="{reverse("movimiento_lista")}"' in html
    assert f'href="{reverse("alertas")}"' in html
    assert f'href="{reverse("configuracion")}"' not in html


@pytest.mark.django_db
def test_navbar_marca_ruta_activa_con_aria_current(client, usuario_admin):
    client.force_login(usuario_admin)
    resp = client.get(reverse("producto_lista"))
    html = resp.content.decode()

    assert resp.status_code == 200
    assert f'href="{reverse("producto_lista")}"\n           aria-current="page"' in html


@pytest.mark.django_db
def test_superusuario_sin_negocio_no_falla_al_renderizar_navbar(client):
    superusuario = Usuario.objects.create_superuser(
        email="super-nav@prueba.cl",
        nombre="Super Navbar",
        password="PruebaLocal-2026",
    )
    client.force_login(superusuario)
    resp = client.get(reverse("login"))
    # Un superusuario autenticado en /cuentas/login/ o cualquier vista base no debe fallar por falta de negocio.
    assert resp.status_code == 200
    assert 'aria-label="Navegación principal"' in resp.content.decode()
    assert "/catalogo/" not in resp.content.decode()
