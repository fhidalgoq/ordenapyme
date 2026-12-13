"""Tests de login (plan.md §11: T-01, T-02; RN-14)."""

import pytest

URL_LOGIN = "/cuentas/login/"


@pytest.mark.django_db
def test_t01_login_valido_redirige_al_tablero(client, usuario_admin):
    """T-01: credenciales correctas → 302 a `/` y sesión iniciada."""
    respuesta = client.post(
        URL_LOGIN,
        {"username": usuario_admin.email, "password": "PruebaLocal-2026"},
        follow=True,
    )

    assert respuesta.status_code == 200
    assert respuesta.redirect_chain[0][0] == "/"
    assert "_auth_user_id" in client.session

    # El acceso queda registrado (RN: último acceso).
    usuario_admin.refresh_from_db()
    assert usuario_admin.ultimo_acceso is not None

    assert "Tablero" in respuesta.content.decode()


@pytest.mark.django_db
def test_t01b_logout_solo_por_post(client, usuario_admin):
    """§6 de plan.md: el logout es POST; un GET no cierra la sesión."""
    client.force_login(usuario_admin)

    respuesta = client.get("/cuentas/logout/")
    assert respuesta.status_code == 405
    assert "_auth_user_id" in client.session


@pytest.mark.django_db
def test_t02_login_fallido_mensaje_generico(client, usuario_admin):
    """T-02: el error no revela si el email existe o no."""
    mensaje = "Email o contraseña incorrectos."

    # Email inexistente.
    respuesta_inexistente = client.post(
        URL_LOGIN, {"username": "nadie@prueba.cl", "password": "clave-mala"}
    )
    assert respuesta_inexistente.status_code == 200
    contenido_inexistente = respuesta_inexistente.content.decode()

    # Email existente con contraseña incorrecta.
    respuesta_existente = client.post(
        URL_LOGIN, {"username": usuario_admin.email, "password": "clave-mala"}
    )
    assert respuesta_existente.status_code == 200
    contenido_existente = respuesta_existente.content.decode()

    assert mensaje in contenido_inexistente
    assert mensaje in contenido_existente
    # Ningún intento dejó sesión abierta.
    assert "_auth_user_id" not in client.session