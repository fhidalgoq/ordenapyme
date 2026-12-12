"""Tests de bloqueo por intentos fallidos (plan.md §11: T-23; RN-16)."""

import pytest
from django.test import override_settings


@pytest.mark.django_db
@override_settings(AXES_ENABLED=True)
def test_t23_cinco_intentos_fallidos_bloquean_la_cuenta(client, usuario_admin):
    """RN-16: tras 5 intentos fallidos la cuenta se bloquea 15 minutos."""
    url = "/cuentas/login/"

    for _ in range(5):
        client.post(url, {"username": usuario_admin.email, "password": "clave-mala"})

    # Con la cuenta bloqueada, ni siquiera la contraseña correcta entra.
    respuesta = client.post(
        url, {"username": usuario_admin.email, "password": "PruebaLocal-2026"}
    )
    contenido = respuesta.content.decode()

    assert "_auth_user_id" not in client.session
    assert "Demasiados intentos. Intenta nuevamente en 15 minutos." in contenido