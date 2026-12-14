"""URLs de ventas (plan.md §6 y §7.6–7.8).

Todo requiere login; la anulación solo acepta POST (§6 regla 5).
"""

from django.urls import path

from .views import VentaAnularView, VentaDetalleView, VentaListaView, VentaNuevaView

urlpatterns = [
    path("", VentaListaView.as_view(), name="venta_lista"),
    path("nueva/", VentaNuevaView.as_view(), name="venta_nueva"),
    path("<int:pk>/", VentaDetalleView.as_view(), name="venta_detalle"),
    path("<int:pk>/anular/", VentaAnularView.as_view(), name="venta_anular"),
]