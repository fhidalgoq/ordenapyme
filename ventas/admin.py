from django.contrib import admin

from cuentas.admin_mixins import SoloLecturaAdminMixin

from .models import Auditoria, Venta, VentaItem


class VentaItemInline(admin.TabularInline):
    model = VentaItem
    extra = 0
    can_delete = False
    readonly_fields = ("producto", "cantidad", "precio_unitario", "costo_unitario")

    def has_add_permission(self, request, obj=None):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Venta)
class VentaAdmin(SoloLecturaAdminMixin, admin.ModelAdmin):
    list_display = ("folio", "negocio", "fecha", "canal", "total", "estado", "usuario")
    list_filter = ("negocio", "canal", "estado")
    search_fields = ("folio",)
    inlines = (VentaItemInline,)


@admin.register(VentaItem)
class VentaItemAdmin(SoloLecturaAdminMixin, admin.ModelAdmin):
    list_display = (
        "venta",
        "producto",
        "cantidad",
        "precio_unitario",
        "costo_unitario",
    )
    list_filter = ("venta__negocio",)
    search_fields = ("venta__folio", "producto__nombre", "producto__sku")


@admin.register(Auditoria)
class AuditoriaAdmin(SoloLecturaAdminMixin, admin.ModelAdmin):
    list_display = ("creado_en", "accion", "entidad", "entidad_id", "usuario", "ip")
    list_filter = ("accion", "entidad")
    search_fields = ("accion", "entidad", "usuario__email")