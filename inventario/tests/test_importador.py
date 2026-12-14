"""Tests del importador CSV `importar_catalogo` (plan.md §9, RN-14, T-19)."""

from pathlib import Path

import pytest
from django.core.management.base import CommandError
from django.core.management import call_command

import inventario.management.commands.importar_catalogo as modulo
from inventario.models import Categoria, Proveedor, Producto
from ventas.models import Auditoria

ENCABEZADO = (
    "sku,nombre,categoria,proveedor,condicion,precio_venta,costo,"
    "stock,stock_minimo,pieza_unica,publicado,descripcion"
)


def _csv(*filas: str) -> str:
    return "\n".join([ENCABEZADO, *filas]) + "\n"


@pytest.fixture
def archivo_csv(tmp_path):
    """Escribe un CSV en tmp_path y devuelve su ruta."""

    def _crear(contenido: str) -> Path:
        ruta = tmp_path / "catalogo.csv"
        ruta.write_text(contenido, encoding="utf-8")
        return ruta

    return _crear


@pytest.fixture(autouse=True)
def rechazos_en_tmp(monkeypatch, tmp_path):
    """Los rechazos se escriben en tmp_path, nunca en el directorio del proyecto."""
    monkeypatch.setattr(modulo, "_RUTA_RECHAZOS", tmp_path / "rechazos.csv")


@pytest.mark.django_db
def test_importador_crea_productos_categoria_proveedor_y_auditoria(negocio, archivo_csv):
    ruta = archivo_csv(
        _csv(
            'SKU-1,Pelota de fútbol,Juguetes,Distribuidora,nuevo,15900,9000,12,4,no,si,Pelota oficial',
            'PU-1,Figura única,Coleccionables,Colección Conce,reacondicionado,89900,60000,1,0,si,no,Solo una unidad',
        )
    )

    call_command("importar_catalogo", archivo=str(ruta), negocio=negocio.pk)

    assert Producto.objects.filter(negocio=negocio).count() == 2
    pelota = Producto.objects.get(negocio=negocio, sku="SKU-1")
    assert pelota.precio_venta == 15900
    assert pelota.stock == 12
    assert pelota.categoria.nombre == "Juguetes"
    assert pelota.proveedor.nombre == "Distribuidora"

    unica = Producto.objects.get(negocio=negocio, sku="PU-1")
    assert unica.pieza_unica is True
    # Regla del modelo: la pieza única no conserva stock mínimo.
    assert unica.stock_minimo == 0

    assert Categoria.objects.filter(negocio=negocio).count() == 2
    assert Proveedor.objects.filter(negocio=negocio).count() == 2
    auditoria = Auditoria.objects.filter(accion="importar_catalogo", entidad="Producto").first()
    assert auditoria is not None
    assert auditoria.datos["creados"] == 2


@pytest.mark.django_db
def test_importador_actualizar_producto_existente_no_cambia_stock(negocio, producto_factory, archivo_csv):
    existente = producto_factory(sku="SKU-1", nombre="Nombre viejo", precio_venta=5000, stock=7)

    ruta = archivo_csv(
        _csv('SKU-1,Nombre nuevo,Juguetes,Distribuidora,usado,20000,12000,99,3,no,si,Descripción nueva')
    )
    call_command("importar_catalogo", archivo=str(ruta), negocio=negocio.pk)

    existente.refresh_from_db()
    # §9.8 — el stock de un producto existente no cambia con la importación.
    assert existente.stock == 7
    assert existente.nombre == "Nombre nuevo"
    assert existente.precio_venta == 20000
    assert existente.movimientos.count() == 0


@pytest.mark.django_db
def test_importador_dry_run_no_escribe_nada(negocio, archivo_csv):
    ruta = archivo_csv(_csv('SKU-1,Pelota de fútbol,Juguetes,Distribuidora,nuevo,15900,9000,12,4,no,si,'))

    call_command("importar_catalogo", archivo=str(ruta), negocio=negocio.pk, dry_run=True)

    assert Producto.objects.count() == 0
    assert Categoria.objects.count() == 0


@pytest.mark.django_db
def test_importador_con_error_no_escribe_nada(negocio, producto_factory, archivo_csv):
    """T-19 / RN-14: un solo error en el CSV cancela toda la importación."""
    antes = Producto.objects.count()

    ruta = archivo_csv(
        _csv(
            'SKU-1,Pelota de fútbol,Juguetes,Distribuidora,nuevo,15900,9000,12,4,no,si,',
            'SKU-2,Otro producto,Juguetes,Distribuidora,condicion inventada,1000,500,3,1,no,si,',
        )
    )

    with pytest.raises(CommandError):
        call_command("importar_catalogo", archivo=str(ruta), negocio=negocio.pk)

    # No se escribió ni una fila nueva.
    assert Producto.objects.count() == antes
    assert Auditoria.objects.filter(accion="importar_catalogo").count() == 0


@pytest.mark.django_db
def test_importador_con_error_genera_rechazos_csv(negocio, archivo_csv):
    ruta = archivo_csv(_csv('SKU-1,Pelota,Juguetes,Distribuidora,malo,15900,9000,12,4,no,si,'))

    with pytest.raises(CommandError):
        call_command("importar_catalogo", archivo=str(ruta), negocio=negocio.pk)

    rechazos = modulo._RUTA_RECHAZOS.read_text(encoding="utf-8")
    assert "linea,motivo,contenido" in rechazos
    assert "Condición inválida" in rechazos


@pytest.mark.django_db
def test_importador_requiere_negocio_cuando_hay_mas_de_uno(negocio, otro_negocio, archivo_csv):
    ruta = archivo_csv(_csv('SKU-1,Pelota,Juguetes,Distribuidora,nuevo,15900,9000,12,4,no,si,'))

    with pytest.raises(CommandError):
        call_command("importar_catalogo", archivo=str(ruta))


@pytest.mark.django_db
def test_importador_rechaza_encabezado_incorrecto(negocio, archivo_csv):
    ruta = archivo_csv("sku,nombre\nSKU-1,Pelota\n")

    with pytest.raises(CommandError):
        call_command("importar_catalogo", archivo=str(ruta), negocio=negocio.pk)

    assert Producto.objects.count() == 0