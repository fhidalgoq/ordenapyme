"""Mixins de acceso (plan.md §6 regla 5 y RN-08).

`SoloAdminMixin` responde **403** con un mensaje claro cuando un vendedor
intenta entrar a una vista o URL de admin. No redirige en silencio ni muestra
la pantalla vacía.
"""

from django.contrib.auth.mixins import UserPassesTestMixin
from django.http import HttpResponseForbidden
from django.shortcuts import render


class SoloAdminMixin(UserPassesTestMixin):
    """Permite el acceso solo a usuarios con rol admin (o superusuario)."""

    def test_func(self) -> bool:
        user = self.request.user
        return user.is_authenticated and user.es_admin

    def handle_no_permission(self):
        if not self.request.user.is_authenticated:
            # LoginRequiredMixin (si está en la MRO) se encarga del redirect.
            from django.contrib.auth.views import redirect_to_login

            return redirect_to_login(self.request.get_full_path())
        messages_error = "No tienes permiso para esta acción."
        return HttpResponseForbidden(
            render(
                self.request,
                "403.html",
                status=403,
                context={"mensaje": messages_error},
            )
        )