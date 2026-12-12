"""URLs de cuentas (plan.md §6).

- `login` → `/cuentas/login/` (GET/POST, solo anónimo).
- `logout` → `/cuentas/logout/` (POST, autenticado; CSRF obligatorio).
"""

from django.contrib.auth.views import LoginView, LogoutView
from django.urls import path

from .forms import LoginForm

urlpatterns = [
    path(
        "login/",
        LoginView.as_view(
            template_name="cuentas/login.html",
            authentication_form=LoginForm,
        ),
        name="login",
    ),
    path("logout/", LogoutView.as_view(), name="logout"),
]