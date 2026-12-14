from django.db import models
from django.db.models import Q
from django.utils import timezone

from cuentas.managers import ParaNegocioManager


class Venta(models.Model):
    CANAL_CHOICES = [
        ("tienda", "Tienda"),
        ("instagram", "Instagram"),
        ("whatsapp", "WhatsApp"),
        ("otro", "Otro"),
    ]
    ESTADO_CHOICES = [
        ("confirmada", "Confirmada"),
        ("anulada", "Anulada"),
    ]

    negocio = models.ForeignKey(
        "cuentas.Negocio", on_delete=models.PROTECT, related_name="ventas"
    )
    folio = models.CharField(max_length=20)
    fecha = models.DateTimeField(auto_now_add=True)
    canal = models.CharField(max_length=15, choices=CANAL_CHOICES)
    total = models.PositiveIntegerField(default=0)
    estado = models.CharField(
        max_length=12, choices=ESTADO_CHOICES, default="confirmada"
    )
    usuario = models.ForeignKey(
        "cuentas.Usuario", on_delete=models.PROTECT, related_name="ventas"
    )

    objects = ParaNegocioManager()

    class Meta:
        unique_together = (("negocio", "folio"),)
        ordering = ["-fecha"]

    def __str__(self):
        return f"{self.folio} · {self.get_canal_display()} · ${self.total:,}".replace(",", ".")

    @property
    def anulable(self) -> bool:
        # fecha se guarda en UTC; se compara en hora local de Santiago.
        return self.estado == "confirmada" and (
            timezone.localtime(self.fecha).date() == timezone.localdate()
        )


class VentaItem(models.Model):
    """Ítem de una venta. No lleva negocio_id: hereda el negocio por la venta."""

    venta = models.ForeignKey(Venta, on_delete=models.CASCADE, related_name="items")
    producto = models.ForeignKey(
        "inventario.Producto", on_delete=models.PROTECT, related_name="venta_items"
    )
    cantidad = models.PositiveIntegerField()
    precio_unitario = models.PositiveIntegerField()
    costo_unitario = models.PositiveIntegerField(default=0)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(cantidad__gt=0), name="ventaitem_cantidad_positiva"
            ),
        ]

    @property
    def subtotal(self) -> int:
        """Solo presentación: cantidad × precio unitario."""
        return self.cantidad * self.precio_unitario

    def __str__(self):
        return f"{self.cantidad} × {self.producto.nombre}"


class Auditoria(models.Model):
    """Registro de solo lectura. No lleva negocio_id: hereda por el usuario."""

    usuario = models.ForeignKey(
        "cuentas.Usuario", on_delete=models.SET_NULL, null=True
    )
    accion = models.CharField(max_length=40)
    entidad = models.CharField(max_length=40)
    entidad_id = models.BigIntegerField(null=True)
    datos = models.JSONField(null=True, blank=True)
    ip = models.GenericIPAddressField(null=True, blank=True)
    creado_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-creado_en"]

    def __str__(self):
        return f"{self.accion} · {self.entidad}"