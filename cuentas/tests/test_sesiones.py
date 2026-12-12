"""Tests de sesión (plan.md §11: T-22; RN-15)."""

import pytest
from django.conf import settings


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