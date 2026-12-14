"""URLs de inventario (plan.md §6).

Rutas de productos y movimientos. Las vistas de escritura son solo admin
(`SoloAdminMixin`); el vendedor recibe 403 (RN-08).
"""

from django.urls import path

from . import views

urlpatterns = [
    path("productos/", views.ProductoListaView.as_view(), name="producto_lista"),
    path("movimientos/", views.MovimientoListaView.as_view(), name="movimiento_lista"),
    path("productos/nuevo/", views.ProductoCrearView.as_view(), name="producto_crear"),
    path(
        "productos/<int:pk>/",
        views.ProductoDetalleView.as_view(),
        name="producto_detalle",
    ),
    path(
        "productos/<int:pk>/editar/",
        views.ProductoEditarView.as_view(),
        name="producto_editar",
    ),
    path(
        "productos/<int:pk>/publicar/",
        views.ProductoPublicarView.as_view(),
        name="producto_publicar",
    ),
    path(
        "productos/<int:pk>/estado/",
        views.ProductoCambiarEstadoView.as_view(),
        name="producto_estado",
    ),
    path(
        "productos/<int:pk>/entrada/",
        views.MovimientoEntradaView.as_view(),
        name="movimiento_entrada",
    ),
    path(
        "productos/<int:pk>/salida/",
        views.MovimientoSalidaView.as_view(),
        name="movimiento_salida",
    ),
    path(
        "productos/<int:pk>/ajuste/",
        views.MovimientoAjusteView.as_view(),
        name="movimiento_ajuste",
    ),
]