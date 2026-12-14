"""Vistas de cuentas (plan.md §6 y §7.11).

`configuracion` es una sola vista con dos formularios distinguidos por el campo
oculto `accion`: `guardar_negocio` o `crear_vendedor`. Solo admin (RN-08): el
vendedor no ve configuración ni costos.
"""

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.http import HttpResponseForbidden
from django.shortcuts import redirect, render
from django.urls import reverse_lazy
from django.views import View

from .forms import NegocioForm, VendedorForm
from .mixins import SoloAdminMixin
from .models import Usuario


class ConfiguracionView(LoginRequiredMixin, SoloAdminMixin, View):
    """Configuración del negocio y gestión de vendedores (§7.11)."""

    template_name = "cuentas/configuracion.html"

    def _contexto(self, request, negocio_form=None, vendedor_form=None):
        return {
            "negocio": request.negocio,
            "negocio_form": negocio_form or NegocioForm(instance=request.negocio),
            "vendedor_form": vendedor_form or VendedorForm(),
            "usuarios": Usuario.objects.filter(negocio=request.negocio).order_by("nombre"),
        }

    def get(self, request):
        if request.negocio is None:
            return self._sin_negocio(request)
        return render(
            request, self.template_name, self._contexto(request)
        )

    def post(self, request):
        if request.negocio is None:
            return self._sin_negocio(request)
        accion = request.POST.get("accion")
        if accion == "guardar_negocio":
            form = NegocioForm(
                request.POST, request.FILES, instance=request.negocio
            )
            if form.is_valid():
                form.save()
                messages.success(request, "Configuración guardada.")
                return redirect("configuracion")
            return render(
                request,
                self.template_name,
                self._contexto(request, negocio_form=form),
                status=422,
            )
        if accion == "crear_vendedor":
            form = VendedorForm(request.POST)
            if form.is_valid():
                Usuario.objects.create_user(
                    email=form.cleaned_data["email"],
                    nombre=form.cleaned_data["nombre"],
                    password=form.cleaned_data["password"],
                    rol="vendedor",
                    negocio=request.negocio,
                )
                messages.success(request, "Vendedor creado.")
                return redirect("configuracion")
            return render(
                request,
                self.template_name,
                self._contexto(request, vendedor_form=form),
                status=422,
            )
        messages.error(request, "Acción no reconocida.")
        return redirect("configuracion")

    def _sin_negocio(self, request):
        """Superusuario sin negocio: no hay nada que configurar."""
        return HttpResponseForbidden(
            render(request, "403.html", status=403, context={"mensaje": "No tienes permiso para esta acción."})
        )