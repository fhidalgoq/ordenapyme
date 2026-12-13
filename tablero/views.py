from django.contrib.auth.decorators import login_required
from django.shortcuts import render


@login_required
def inicio(request):
    """Tablero temporal de P6. P9 lo reemplaza con las cifras reales."""
    return render(request, "tablero/inicio.html")