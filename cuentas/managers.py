"""Managers del dominio cuentas (plan.md §4.3 y §5.4)."""

from django.contrib.auth.base_user import BaseUserManager
from django.db import models


class UsuarioManager(BaseUserManager):
    """Autenticación por email, no por username."""

    def create_user(self, email, nombre, password=None, **extra):
        email = self.normalize_email(email).lower()
        extra.setdefault("rol", "vendedor")
        usuario = self.model(email=email, nombre=nombre, **extra)
        usuario.set_password(password)
        usuario.save()
        return usuario

    def create_superuser(self, email, nombre, password=None, **extra):
        extra.setdefault("rol", "admin")
        extra.setdefault("is_staff", True)
        extra.setdefault("is_superuser", True)
        return self.create_user(email, nombre, password, **extra)

    def get_by_natural_key(self, username):
        # login con email sin distinguir mayúsculas
        return self.get(**{f"{self.model.USERNAME_FIELD}__iexact": username})


class ParaNegocioQuerySet(models.QuerySet):
    def del_negocio(self, negocio):
        return self.filter(negocio=negocio)


class ParaNegocioManager(models.Manager.from_queryset(ParaNegocioQuerySet)):
    pass