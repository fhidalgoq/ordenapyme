"""Vistas de inventario (plan.md §6, §7.3–7.5 y §7.11).

Reglas: toda consulta se filtra por el negocio de la sesión; los cambios de
stock pasan siempre por `servicios.py` (§8.1), nunca por un `save()` suelto
(AGENTS.md §6). Las vistas de admin usan `SoloAdminMixin` (RN-08): el vendedor
recibe 403 y no ve costos ni márgenes.
"""

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.db.models import Q
from django.http import HttpResponseNotAllowed
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.views import View
from django.views.generic import CreateView, DetailView, ListView, UpdateView

from cuentas.mixins import SoloAdminMixin

from .excepciones import ErrorDeNegocio
from .forms import (
    MovimientoAjusteForm,
    MovimientoEntradaForm,
    MovimientoSalidaForm,
    ProductoForm,
)
from .models import CONDICION_CHOICES, Categoria, Movimiento, Producto
from .servicios import ajustar_stock, registrar_entrada, registrar_salida

_POR_PAGINA = 25


class ProductoListaView(LoginRequiredMixin, ListView):
    """Listado de productos con buscador y filtros (§7.3). Paginación 25."""

    model = Producto
    template_name = "inventario/lista.html"
    context_object_name = "productos"
    paginate_by = _POR_PAGINA

    def get_queryset(self):
        qs = (
            Producto.objects.filter(negocio=self.request.negocio)
            .select_related("categoria")
            .order_by("nombre")
        )
        q = self.request.GET.get("q", "").strip()
        if q:
            qs = qs.filter(Q(nombre__icontains=q) | Q(sku__icontains=q))

        categoria = self.request.GET.get("categoria", "")
        if categoria.isdigit():
            qs = qs.filter(categoria_id=int(categoria))

        condicion = self.request.GET.get("condicion", "")
        if condicion in dict(CONDICION_CHOICES):
            qs = qs.filter(condicion=condicion)

        estado = self.request.GET.get("estado", "")
        if estado == "activo":
            qs = qs.filter(activo=True)
        elif estado == "inactivo":
            qs = qs.filter(activo=False)

        disponibilidad = self.request.GET.get("disponibilidad", "")
        if disponibilidad == "con_stock":
            qs = qs.filter(stock__gt=0)
        elif disponibilidad == "sin_stock":
            qs = qs.filter(stock=0)

        tipo = self.request.GET.get("tipo", "")
        if tipo == "pieza_unica":
            qs = qs.filter(pieza_unica=True)
        elif tipo == "stock":
            qs = qs.filter(pieza_unica=False)

        if self.request.GET.get("orden") == "stock":
            qs = qs.order_by("-stock", "nombre")
        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["categorias"] = Categoria.objects.filter(
            negocio=self.request.negocio
        ).order_by("nombre")
        ctx["q"] = self.request.GET.get("q", "")
        ctx["filtro_categoria"] = self.request.GET.get("categoria", "")
        ctx["filtro_condicion"] = self.request.GET.get("condicion", "")
        ctx["filtro_estado"] = self.request.GET.get("estado", "")
        ctx["filtro_disponibilidad"] = self.request.GET.get("disponibilidad", "")
        ctx["filtro_tipo"] = self.request.GET.get("tipo", "")
        ctx["orden"] = self.request.GET.get("orden", "nombre")
        return ctx


class ProductoDetalleView(LoginRequiredMixin, DetailView):
    """Ficha del producto con sus últimos 20 movimientos (§7.4)."""

    model = Producto
    template_name = "inventario/detalle.html"
    context_object_name = "producto"

    def get_queryset(self):
        return Producto.objects.filter(negocio=self.request.negocio)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        producto = self.object
        ctx["movimientos"] = (
            producto.movimientos.select_related("usuario").order_by("-creado_en")[:20]
        )
        return ctx


class _ProductoAdminWriteMixin:
    """Base de las vistas de escritura de productos (solo admin)."""

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["negocio"] = self.request.negocio
        return kwargs


class ProductoCrearView(LoginRequiredMixin, SoloAdminMixin, _ProductoAdminWriteMixin, CreateView):
    model = Producto
    form_class = ProductoForm
    template_name = "inventario/form.html"
    success_url = reverse_lazy("producto_lista")

    def form_valid(self, form):
        form.instance.negocio = self.request.negocio
        messages.success(self.request, f"Producto «{form.instance.nombre}» creado.")
        return super().form_valid(form)


class ProductoEditarView(
    LoginRequiredMixin, SoloAdminMixin, _ProductoAdminWriteMixin, UpdateView
):
    model = Producto
    form_class = ProductoForm
    template_name = "inventario/form.html"

    def get_queryset(self):
        return Producto.objects.filter(negocio=self.request.negocio)

    def get_success_url(self):
        return reverse_lazy("producto_detalle", kwargs={"pk": self.object.pk})

    def form_valid(self, form):
        messages.success(
            self.request, f"Producto «{form.instance.nombre}» actualizado."
        )
        return super().form_valid(form)


class _ProductoToggleView(LoginRequiredMixin, SoloAdminMixin, View):
    """Cambio de estado por POST únicamente (GET → 405)."""

    campo = None  # "publicado" o "activo"; lo define cada subclase
    mensajes = {}

    def get(self, request, *args, **kwargs):
        return HttpResponseNotAllowed(["POST"])

    def post(self, request, pk):
        producto = get_object_or_404(Producto.objects.filter(negocio=request.negocio), pk=pk)
        valor_actual = getattr(producto, self.campo)
        setattr(producto, self.campo, not valor_actual)
        producto.save(update_fields=[self.campo])
        messages.success(request, self.mensajes[not valor_actual])
        return redirect("producto_detalle", pk=producto.pk)


class ProductoPublicarView(_ProductoToggleView):
    campo = "publicado"
    mensajes = {True: "Producto publicado.", False: "Producto despublicado."}


class ProductoCambiarEstadoView(_ProductoToggleView):
    campo = "activo"
    mensajes = {True: "Producto activado.", False: "Producto desactivado."}


class _MovimientoView(LoginRequiredMixin, SoloAdminMixin, View):
    """Base de entrada/salida/ajuste: consume los servicios (§8.1)."""

    template_name = "inventario/movimiento_form.html"
    form_class = None
    tipo = ""  # texto del encabezado

    def get_producto(self, request, pk):
        return get_object_or_404(Producto.objects.filter(negocio=request.negocio), pk=pk)

    def _render(self, request, producto, form, status=200):
        return render(
            request,
            self.template_name,
            {
                "producto": producto,
                "form": form,
                "tipo": self.tipo,
                "form_class": type(form).__name__,
            },
            status=status,
        )

    def get(self, request, pk):
        producto = self.get_producto(request, pk)
        form = self.form_class()
        return self._render(request, producto, form)

    def post(self, request, pk):
        producto = self.get_producto(request, pk)
        form = self.form_class(request.POST)
        if not form.is_valid():
            return self._render(request, producto, form, status=422)
        try:
            movimiento = self._ejecutar(request, producto, form.cleaned_data)
        except ErrorDeNegocio as exc:
            messages.error(request, str(exc))
            return redirect("producto_detalle", pk=producto.pk)
        if movimiento is None:
            messages.info(request, "El stock no cambió.")
        else:
            anterior = self._stock_anterior(producto, movimiento)
            messages.success(
                request, f"Stock actualizado: {anterior} → {producto.stock}."
            )
        return redirect("producto_detalle", pk=producto.pk)

    def _ejecutar(self, request, producto, data):  # pragma: no cover - abstracto
        raise NotImplementedError

    def _stock_anterior(self, producto, movimiento):
        """Stock antes del movimiento (solo para el mensaje de confirmación)."""
        if movimiento.tipo == "entrada":
            return producto.stock - movimiento.cantidad
        if movimiento.tipo == "salida":
            return producto.stock + movimiento.cantidad
        anterior, _, nuevo = movimiento.referencia.partition("->")
        return anterior


class MovimientoEntradaView(_MovimientoView):
    form_class = MovimientoEntradaForm
    tipo = "entrada"

    def _ejecutar(self, request, producto, data):
        return registrar_entrada(
            negocio=request.negocio,
            producto=producto,
            cantidad=data["cantidad"],
            costo_unitario=data.get("costo_unitario"),
            motivo=data["motivo"],
            usuario=request.user,
        )


class MovimientoSalidaView(_MovimientoView):
    form_class = MovimientoSalidaForm
    tipo = "salida"

    def _ejecutar(self, request, producto, data):
        return registrar_salida(
            negocio=request.negocio,
            producto=producto,
            cantidad=data["cantidad"],
            motivo=data["motivo"],
            usuario=request.user,
        )


class MovimientoAjusteView(_MovimientoView):
    form_class = MovimientoAjusteForm
    tipo = "ajuste"

    def _ejecutar(self, request, producto, data):
        return ajustar_stock(
            negocio=request.negocio,
            producto=producto,
            stock_nuevo=data["stock_nuevo"],
            motivo=data["motivo"],
            usuario=request.user,
        )


class MovimientoListaView(LoginRequiredMixin, ListView):
    """Historial de movimientos del negocio (§7.5). Paginación 25."""

    model = Movimiento
    template_name = "inventario/movimientos.html"
    context_object_name = "movimientos"
    paginate_by = _POR_PAGINA

    def get_queryset(self):
        return (
            Movimiento.objects.filter(negocio=self.request.negocio)
            .select_related("producto", "usuario")
            .order_by("-creado_en")
        )