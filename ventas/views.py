"""Vistas de ventas (plan.md §6 y §7.6–7.8).

Reglas: toda consulta se filtra por el negocio de la sesión; registrar y
anular pasan siempre por `servicios.py` (§8.2), nunca por un save() suelto
(AGENTS.md §6). El vendedor no ve costos (RN-08/RN-17) y solo el admin puede
anular ventas; GET a la anulación responde 405.
"""

import json

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.db.models import Count, Sum
from django.http import HttpResponseNotAllowed
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.dateparse import parse_date
from django.views import View
from django.views.generic import DetailView, ListView

from cuentas.mixins import SoloAdminMixin
from inventario.excepciones import ErrorDeNegocio
from inventario.models import Producto

from .forms import VentaForm
from .models import Venta
from .servicios import anular_venta, registrar_venta

_POR_PAGINA = 25


def _parsear_carrito(raw: str) -> list[dict] | None:
    """Convierte el JSON del carrito a [{"producto_id": int, "cantidad": int}].

    Devuelve None si el contenido no es un carrito válido. La validación de
    negocio y stock la hace el servicio; acá solo se normaliza la entrada.
    """
    try:
        lineas = json.loads(raw) if raw else []
    except (TypeError, ValueError):
        return None
    if not isinstance(lineas, list):
        return None

    items = []
    for linea in lineas:
        if not isinstance(linea, dict):
            return None
        try:
            producto_id = int(linea["producto_id"])
            cantidad = int(linea["cantidad"])
        except (KeyError, TypeError, ValueError):
            return None
        if cantidad <= 0:
            return None
        items.append({"producto_id": producto_id, "cantidad": cantidad})
    return items


class VentaNuevaView(LoginRequiredMixin, View):
    """Nueva venta en tres pasos (§7.7).

    El buscador filtra en memoria con Alpine.js (sin API): la vista entrega
    `productos_json` y el carrito vuelve por un campo oculto en el POST.
    """

    template_name = "ventas/nueva.html"

    def _productos_json(self) -> list[dict]:
        productos = (
            Producto.objects.filter(negocio=self.request.negocio, activo=True)
            .order_by("nombre")
            .values("id", "sku", "nombre", "precio_venta", "stock", "pieza_unica")
        )
        return list(productos)

    def _render(self, *, form=None, carrito_previo=None):
        return render(
            self.request,
            self.template_name,
            {
                "form": form if form is not None else VentaForm(),
                "productos_json": self._productos_json(),
                "carrito_previo": carrito_previo or [],
            },
        )

    def get(self, request):
        return self._render()

    def post(self, request):
        items = _parsear_carrito(request.POST.get("carrito", ""))
        if items is None:
            messages.error(
                request, "El carrito contiene datos inválidos. Vuelve a intentarlo."
            )
            return redirect("venta_nueva")

        form = VentaForm(request.POST)
        if not form.is_valid():
            return self._render(form=form, carrito_previo=items)

        try:
            venta = registrar_venta(
                negocio=request.negocio,
                usuario=request.user,
                canal=form.cleaned_data["canal"],
                items=items,
            )
        except ErrorDeNegocio as exc:
            messages.error(request, str(exc))
            return self._render(form=form, carrito_previo=items)

        messages.success(request, f"Venta {venta.folio} registrada.")
        return redirect("venta_detalle", pk=venta.pk)


class VentaListaView(LoginRequiredMixin, ListView):
    """Listado de ventas con filtros y paginación 25 (§7.6)."""

    model = Venta
    template_name = "ventas/lista.html"
    context_object_name = "ventas"
    paginate_by = _POR_PAGINA

    def get_queryset(self):
        qs = (
            Venta.objects.filter(negocio=self.request.negocio)
            .select_related("usuario")
            .annotate(cantidad_items=Count("items"))
            .order_by("-fecha", "-id")
        )

        desde = parse_date(self.request.GET.get("desde", ""))
        if desde:
            qs = qs.filter(fecha__date__gte=desde)
        hasta = parse_date(self.request.GET.get("hasta", ""))
        if hasta:
            qs = qs.filter(fecha__date__lte=hasta)

        canal = self.request.GET.get("canal", "")
        if canal in dict(Venta.CANAL_CHOICES):
            qs = qs.filter(canal=canal)

        estado = self.request.GET.get("estado", "")
        if estado in dict(Venta.ESTADO_CHOICES):
            qs = qs.filter(estado=estado)

        return qs

    def get_context_data(self, **kwargs):
        contexto = super().get_context_data(**kwargs)
        qs = self.get_queryset()
        contexto["total_periodo"] = qs.aggregate(total=Sum("total"))["total"] or 0
        contexto["canales"] = Venta.CANAL_CHOICES
        contexto["estados"] = Venta.ESTADO_CHOICES
        contexto["filtro_desde"] = self.request.GET.get("desde", "")
        contexto["filtro_hasta"] = self.request.GET.get("hasta", "")
        contexto["filtro_canal"] = self.request.GET.get("canal", "")
        contexto["filtro_estado"] = self.request.GET.get("estado", "")
        return contexto


class VentaDetalleView(LoginRequiredMixin, DetailView):
    """Detalle de una venta (§7.8). El costo unitario solo se muestra al admin."""

    model = Venta
    template_name = "ventas/detalle.html"
    context_object_name = "venta"

    def get_queryset(self):
        return (
            Venta.objects.filter(negocio=self.request.negocio)
            .select_related("usuario")
            .prefetch_related("items__producto")
        )

    def get_context_data(self, **kwargs):
        contexto = super().get_context_data(**kwargs)
        # RN-08/RN-17: el vendedor no ve costos.
        contexto["mostrar_costo"] = self.request.user.es_admin
        return contexto


class VentaAnularView(LoginRequiredMixin, SoloAdminMixin, View):
    """Anulación solo por POST y solo admin (§6 regla 5 y §7.8)."""

    def post(self, request, pk):
        venta = get_object_or_404(Venta.objects.filter(negocio=request.negocio), pk=pk)
        try:
            anular_venta(venta=venta, usuario=request.user)
        except ErrorDeNegocio as exc:
            messages.error(request, str(exc))
        else:
            messages.success(request, f"Venta {venta.folio} anulada.")
        return redirect("venta_detalle", pk=pk)

    def get(self, request, *args, **kwargs):
        return HttpResponseNotAllowed(["POST"])