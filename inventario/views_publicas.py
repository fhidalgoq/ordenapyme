"""Vistas públicas del catálogo (plan.md §7.10).

Sin login. Solo muestra productos `activo=True` y `publicado=True`, y nunca
expone costo, stock exacto ni stock mínimo (RN-09, RN-12).
"""

from django.shortcuts import get_object_or_404, render

from cuentas.models import Negocio

from .models import CONDICION_CHOICES, Categoria, Producto


def catalogo(request, token):
    """Catálogo público de un negocio: `/catalogo/<token>/`."""
    negocio = get_object_or_404(Negocio, token=token)

    productos = (
        Producto.objects.filter(negocio=negocio, activo=True, publicado=True)
        .select_related("categoria")
    )

    categoria_id = request.GET.get("categoria", "")
    condicion = request.GET.get("condicion", "")
    busqueda = request.GET.get("q", "").strip()

    if categoria_id:
        productos = productos.filter(categoria_id=categoria_id)
    if condicion in dict(CONDICION_CHOICES):
        productos = productos.filter(condicion=condicion)
    if busqueda:
        productos = productos.filter(nombre__icontains=busqueda)

    return render(
        request,
        "catalogo/lista.html",
        {
            "negocio": negocio,
            "productos": productos,
            "categorias": Categoria.objects.filter(negocio=negocio),
            "condiciones": CONDICION_CHOICES,
            "filtro_categoria": categoria_id,
            "filtro_condicion": condicion,
            "filtro_busqueda": busqueda,
        },
    )