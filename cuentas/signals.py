"""Señales de cuentas (plan.md §7.1).

Al iniciar sesión se registra la fecha del último acceso del usuario.
"""

from django.contrib.auth.signals import user_logged_in
from django.dispatch import receiver
from django.utils import timezone


@receiver(user_logged_in)
def actualizar_ultimo_acceso(sender, request, user, **kwargs):
    """Guarda `ultimo_acceso` en cada login exitoso."""
    if user.pk is not None:
        user.ultimo_acceso = timezone.now()
        user.save(update_fields=["ultimo_acceso"])