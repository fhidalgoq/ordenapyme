"""URLs raíz del proyecto (plan.md §5.3 y §13).

Las URLs de las apps se irán incluyendo en P6–P10.
En dev, los archivos media se sirven con static() solo cuando DEBUG=True.
"""

from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("cuentas/", include("cuentas.urls")),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)