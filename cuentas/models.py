"""Modelos de cuentas: Negocio y Usuario (plan.md §4.2–4.3)."""

from django.contrib.auth.models import AbstractBaseUser, PermissionsMixin
from django.core.exceptions import ValidationError
from django.db import models

from .managers import UsuarioManager

ROL_CHOICES = [("admin", "Administrador"), ("vendedor", "Vendedor")]


class Negocio(models.Model):
    nombre = models.CharField("nombre", max_length=120)
    rut = models.CharField("rut", max_length=20, blank=True, default="")
    logo = models.ImageField(
        "logo", upload_to="negocios/", null=True, blank=True
    )  # PNG/JPG ≤ 2 MB (validado en formularios)
    color = models.CharField("color", max_length=7, default="#0E2841")
    moneda = models.CharField("moneda", max_length=3, default="CLP")  # fijo en el MVP
    token = models.SlugField(
        "token",
        max_length=40,
        unique=True,
        help_text="Identificador del catálogo público (/catalogo/<token>/).",
    )
    creado_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "negocio"
        verbose_name_plural = "negocios"
        ordering = ["nombre"]

    def save(self, *args, **kwargs):
        if self.token:
            self.token = self.token.strip().lower().replace(" ", "-")
        super().save(*args, **kwargs)

    def __str__(self):
        return self.nombre

    def clean(self):
        # Normaliza el token: minúsculas y espacios por guiones.
        if self.token:
            self.token = self.token.strip().lower().replace(" ", "-")
        qs = Negocio.objects.filter(token=self.token)
        if self.pk:
            qs = qs.exclude(pk=self.pk)
        if qs.exists():
            raise ValidationError(
                {"token": "Ese enlace de catálogo ya está en uso."}
            )


class Usuario(AbstractBaseUser, PermissionsMixin):
    """Usuario del sistema. Autenticación por email; `activo` reemplaza a `is_active`."""

    negocio = models.ForeignKey(
        Negocio,
        on_delete=models.PROTECT,
        related_name="usuarios",
        null=True,
        blank=True,  # NULL solo para el superusuario de arranque
        verbose_name="negocio",
    )
    nombre = models.CharField("nombre", max_length=120)
    email = models.EmailField("email", unique=True)
    rol = models.CharField(
        "rol", max_length=20, choices=ROL_CHOICES, default="vendedor"
    )
    activo = models.BooleanField("activo", default=True)
    ultimo_acceso = models.DateTimeField(null=True, blank=True)
    creado_en = models.DateTimeField(auto_now_add=True)

    # PermissionsMixin no aporta is_staff; sin él el admin de Django rechaza el acceso.
    is_staff = models.BooleanField(default=False)

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["nombre"]

    objects = UsuarioManager()

    class Meta:
        verbose_name = "usuario"
        verbose_name_plural = "usuarios"
        ordering = ["nombre"]

    def __str__(self):
        return f"{self.nombre} ({self.email})"

    @property
    def es_admin(self) -> bool:
        return self.rol == "admin" or self.is_superuser

    def clean(self):
        if not self.is_superuser and self.negocio_id is None:
            raise ValidationError(
                {"negocio": "Todo usuario debe pertenecer a un negocio."}
            )

    def save(self, *args, **kwargs):
        if self.email:
            self.email = self.email.strip().lower()
        # `activo` reemplaza funcionalmente a `is_active`; se mantienen sincronizados.
        self.is_active = self.activo
        super().save(*args, **kwargs)