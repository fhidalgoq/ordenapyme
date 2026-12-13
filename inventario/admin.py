from django.contrib import admin

from cuentas.admin_mixins import SoloLecturaAdminMixin

from .models import Categoria, Movimiento, Producto, Proveedor


@admin.register(Categoria)
class CategoriaAdmin(admin.ModelAdmin):
    list_display = ("nombre", "negocio")
    list_filter = ("negocio",)
    search_fields = ("nombre",)


@admin.register(Proveedor)
class ProveedorAdmin(admin.ModelAdmin):
    list_display = ("nombre", "negocio", "contacto", "telefono", "email")
    list_filter = ("negocio",)
    search_fields = ("nombre", "contacto", "email")


@admin.register(Producto)
class ProductoAdmin(admin.ModelAdmin):
    list_display = (
        "sku",
        "nombre",
        "negocio",
        "condicion",
        "stock",
        "precio_venta",
        "pieza_unica",
        "activo",
    )
    list_filter = ("negocio", "condicion", "pieza_unica", "publicado", "activo")
    search_fields = ("sku", "nombre")
    readonly_fields = ("stock", "ultimo_movimiento", "creado_en", "actualizado_en")
    fieldsets = (
        (None, {"fields": ("negocio", "sku", "nombre", "descripcion")}),
        (
            "Clasificación",
            {"fields": ("categoria", "proveedor", "condicion", "pieza_unica")},
        ),
        ("Precios", {"fields": ("precio_venta", "costo")}),
        ("Stock", {"fields": ("stock", "stock_minimo", "ultimo_movimiento")}),
        ("Catálogo", {"fields": ("publicado", "foto", "activo")}),
        ("Fechas", {"fields": ("creado_en", "actualizado_en")}),
    )


@admin.register(Movimiento)
class MovimientoAdmin(SoloLecturaAdminMixin, admin.ModelAdmin):
    list_display = (
        "creado_en",
        "tipo",
        "producto",
        "cantidad",
        "negocio",
        "usuario",
        "referencia",
    )
    list_filter = ("negocio", "tipo")
    search_fields = ("producto__nombre", "producto__sku", "referencia", "motivo")