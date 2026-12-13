"""Mixin para modelos que en el admin solo se consultan (plan.md §5.2)."""


class SoloLecturaAdminMixin:
    """Sin alta, edición ni borrado: solo consulta."""

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False