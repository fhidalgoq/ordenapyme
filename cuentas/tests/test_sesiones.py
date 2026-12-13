"""Tests de sesión (plan.md §11: T-22; RN-15)."""

from datetime import timedelta

import pytest
from django.conf import settings
from django.contrib.sessions.models import Session
from django.utils import timezone


@pytest.mark.django_db
def test_t22_sesion_expira_a_los_30_minutos_de_inactividad(client, usuario_admin):
    """RN-15: la sesión caduca a los 30 minutos de inactividad."""
    assert settings.SESSION_COOKIE_AGE == 30 * 60
    # Cada request renueva la cookie: el reloj mide inactividad, no login.
    assert settings.SESSION_SAVE_EVERY_REQUEST is True

    respuesta = client.post(
        "/cuentas/login/",
        {"username": usuario_admin.email, "password": "PruebaLocal-2026"},
    )
    cookie_sesion = respuesta.cookies[settings.SESSION_COOKIE_NAME]
    assert int(cookie_sesion["max-age"]) == 30 * 60


@pytest.mark.django_db
def test_t22b_cada_request_renueva_la_cookie(client, usuario_admin):
    """RN-15: el reloj mide inactividad; cada request reemite la cookie."""
    client.post(
        "/cuentas/login/",
        {"username": usuario_admin.email, "password": "PruebaLocal-2026"},
    )

    respuesta = client.get("/")
    cookie = respuesta.cookies.get(settings.SESSION_COOKIE_NAME)

    assert cookie is not None
    assert int(cookie["max-age"]) == 30 * 60


@pytest.mark.django_db
def test_t22c_sesion_vencida_redirige_al_login(client, usuario_admin):
    """Una sesión con `expire_date` pasado no autentica."""
    client.post(
        "/cuentas/login/",
        {"username": usuario_admin.email, "password": "PruebaLocal-2026"},
    )
    clave = client.session.session_key
    Session.objects.filter(session_key=clave).update(
        expire_date=timezone.now() - timedelta(seconds=1)
    )

    respuesta = client.get("/")

    assert respuesta.status_code == 302
    assert "/cuentas/login/" in respuesta["Location"]