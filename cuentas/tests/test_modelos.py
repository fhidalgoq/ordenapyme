import pytest

from cuentas.models import Negocio, Usuario


@pytest.mark.django_db
def test_negocio_save_normaliza_token(negocio_factory):
    negocio = negocio_factory(nombre="JuegaConce", token="  Juega Conce  ")
    assert negocio.token == "juega-conce"

    recargado = Negocio.objects.get(pk=negocio.pk)
    assert recargado.token == "juega-conce"


@pytest.mark.django_db
def test_usuario_save_normaliza_email_y_sincroniza_activo(negocio):
    usuario = Usuario.objects.create_user(
        email="  Vendedor@Prueba.CL ",
        nombre="Vendedor de prueba",
        password="PruebaLocal-2026",
        negocio=negocio,
        rol="vendedor",
        activo=False,
    )
    assert usuario.email == "vendedor@prueba.cl"
    assert usuario.is_active is False

    recargado = Usuario.objects.get(pk=usuario.pk)
    assert recargado.email == "vendedor@prueba.cl"