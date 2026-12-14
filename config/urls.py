"""URLs raíz del proyecto (plan.md §5.3 y §13).

Las URLs de las apps se irán incluyendo en P6–P10.
En dev, los archivos media se sirven con static() solo cuando DEBUG=True.
"""

from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

from cuentas.views import ConfiguracionView
from tablero import views as tablero_views

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", tablero_views.tablero, name="tablero"),
    path("alertas/", tablero_views.alertas, name="alertas"),
    path("cuentas/", include("cuentas.urls")),
    # plan.md §6: la configuración vive en la raíz, no bajo /cuentas/.
    path(
        "configuracion/",
        ConfiguracionView.as_view(),
        name="configuracion",
    ),
    path("ventas/", include("ventas.urls")),
    path("", include("inventario.urls")),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)