"""Modelos de inventario (plan.md §4.4–§4.7)."""

from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q

from cuentas.managers import ParaNegocioManager

CONDICION_CHOICES = [
    ("nuevo", "Nuevo"),
    ("usado", "Usado"),
    ("reacondicionado", "Reacondicionado"),
]

TIPO_MOVIMIENTO_CHOICES = [
    ("entrada", "Entrada"),
    ("salida", "Salida"),
    ("ajuste", "Ajuste"),
]

TAMANO_FOTO_MAXIMO = 5 * 1024 * 1024  # ≤ 5 MB (§4.6)


def validar_tamano_foto(value):
    """Django 6 no trae validador de tamaño integrado; se valida a mano."""
    if value.size > TAMANO_FOTO_MAXIMO:
        raise ValidationError("La foto no puede superar los 5 MB.")


class Categoria(models.Model):
    """Categoría de productos dentro de un negocio (plan.md §4.4)."""

    negocio = models.ForeignKey(
        "cuentas.Negocio", on_delete=models.PROTECT, related_name="categorias"
    )
    nombre = models.CharField(max_length=80)

    objects = ParaNegocioManager()

    class Meta:
        unique_together = (("negocio", "nombre"),)
        ordering = ["nombre"]

    def __str__(self):
        return self.nombre


class Proveedor(models.Model):
    """Proveedor de productos dentro de un negocio (plan.md §4.5)."""

    negocio = models.ForeignKey(
        "cuentas.Negocio", on_delete=models.PROTECT, related_name="proveedores"
    )
    nombre = models.CharField(max_length=120)
    contacto = models.CharField(max_length=120, blank=True, default="")
    telefono = models.CharField(max_length=30, blank=True, default="")
    email = models.EmailField(blank=True, default="")
    notas = models.TextField(blank=True, default="")

    objects = ParaNegocioManager()

    class Meta:
        ordering = ["nombre"]

    def __str__(self):
        return self.nombre


class Producto(models.Model):
    """Producto del inventario de un negocio (plan.md §4.6)."""

    negocio = models.ForeignKey(
        "cuentas.Negocio", on_delete=models.PROTECT, related_name="productos"
    )
    sku = models.CharField(max_length=40)
    nombre = models.CharField(max_length=160)
    descripcion = models.TextField(blank=True, default="")
    categoria = models.ForeignKey(
        Categoria, on_delete=models.SET_NULL, null=True, blank=True
    )
    proveedor = models.ForeignKey(
        Proveedor, on_delete=models.SET_NULL, null=True, blank=True
    )
    condicion = models.CharField(
        max_length=15, choices=CONDICION_CHOICES, default="nuevo"
    )
    precio_venta = models.PositiveIntegerField()  # Pesos enteros
    costo = models.PositiveIntegerField(default=0)  # Pesos enteros
    stock = models.PositiveIntegerField(default=0)
    stock_minimo = models.PositiveIntegerField(default=0)
    pieza_unica = models.BooleanField(default=False)
    publicado = models.BooleanField(default=False)
    foto = models.ImageField(
        upload_to="productos/%Y/%m/",
        null=True,
        blank=True,
        validators=[validar_tamano_foto],
    )
    activo = models.BooleanField(default=True)  # Borrado lógico
    ultimo_movimiento = models.DateTimeField(null=True, blank=True)
    creado_en = models.DateTimeField(auto_now_add=True)
    actualizado_en = models.DateTimeField(auto_now=True)

    objects = ParaNegocioManager()

    class Meta:
        unique_together = (("negocio", "sku"),)
        ordering = ["nombre"]
        indexes = [
            models.Index(fields=["negocio", "activo"]),
            models.Index(fields=["negocio", "categoria"]),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(stock__gte=0), name="producto_stock_no_negativo"
            ),
            models.CheckConstraint(
                condition=Q(precio_venta__gte=0), name="producto_precio_no_negativo"
            ),
            models.CheckConstraint(
                condition=Q(costo__gte=0), name="producto_costo_no_negativo"
            ),
            models.CheckConstraint(
                condition=Q(pieza_unica=False) | Q(stock__lte=1),
                name="producto_pieza_unica_stock_maximo_uno",
            ),
        ]

    def clean(self):
        if self.pieza_unica and self.stock > 1:
            raise ValidationError(
                "Una pieza única no puede tener más de una unidad."
            )
        if self.pieza_unica:
            self.stock_minimo = 0

    @property
    def disponible(self) -> bool:
        return self.stock > 0

    @property
    def margen(self) -> int:
        return self.precio_venta - self.costo

    @property
    def etiqueta_stock(self) -> str:
        return "Pieza única" if self.pieza_unica else "Stock"

    def __str__(self):
        return f"{self.nombre} ({self.sku})"


class Movimiento(models.Model):
    """Movimiento de stock inmutable (plan.md §4.7, RN: se crea y no se edita)."""

    negocio = models.ForeignKey(
        "cuentas.Negocio", on_delete=models.PROTECT, related_name="movimientos"
    )
    producto = models.ForeignKey(
        Producto, on_delete=models.PROTECT, related_name="movimientos"
    )
    tipo = models.CharField(max_length=10, choices=TIPO_MOVIMIENTO_CHOICES)
    cantidad = models.PositiveIntegerField()  # Siempre > 0
    costo_unitario = models.PositiveIntegerField(null=True, blank=True)  # Solo entradas
    motivo = models.CharField(max_length=160)  # Obligatorio en todos los tipos
    referencia = models.CharField(
        max_length=80, blank=True, default=""
    )  # Folio de venta o "anterior->nuevo" en ajustes
    usuario = models.ForeignKey(
        "cuentas.Usuario", on_delete=models.PROTECT, related_name="movimientos"
    )
    creado_en = models.DateTimeField(auto_now_add=True)

    objects = ParaNegocioManager()

    class Meta:
        indexes = [
            models.Index(fields=["producto", "-creado_en"]),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(cantidad__gt=0), name="movimiento_cantidad_positiva"
            ),
        ]

    def save(self, *args, **kwargs):
        # Inmutabilidad: un movimiento ya guardado no se puede modificar.
        if self.pk is not None and type(self).objects.filter(pk=self.pk).exists():
            raise ValueError(
                "Los movimientos son inmutables: no se pueden modificar."
            )
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.get_tipo_display()} {self.cantidad} de {self.producto}"