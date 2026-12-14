"""Carga datos de demostración para el piloto JuegaConce (plan.md §12).

Uso:
    python manage.py cargar_demo

Es idempotente: si ya existe un negocio con token `juegaconce`, no crea nada.
Datos 100% ficticios; nunca se usan datos reales de personas.
"""

import random
from datetime import timedelta

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from cuentas.models import Negocio, Usuario
from inventario.models import Categoria, Movimiento, Proveedor, Producto
from ventas.servicios import anular_venta, registrar_venta

TOKEN = "juegaconce"
CONTRASENA_DEMO = "demo1234"
CANALES = ["tienda", "instagram", "whatsapp", "otro"]

# sku, nombre, categoria, proveedor, condicion, precio, costo, stock_inicial, minimo, unica, publicado
PRODUCTOS = [
    ("JUG-001", "Auto teledirigido todoterreno", "Juguetes", 0, "nuevo", 29900, 18000, 15, 4, False, True),
    ("PEL-002", "Peluche oso grande 60 cm", "Peluches", 1, "nuevo", 19900, 11000, 8, 3, False, True),
    ("JUE-003", "Set de construcción Lego City usado", "Juguetes", 0, "usado", 24900, 15000, 1, 0, True, False),
    ("COL-004", "Figura colección superhéroe 18 cm", "Coleccionables", 2, "nuevo", 34900, 22000, 6, 2, False, True),
    ("JUG-005", "Bicicleta infantil roja", "Juguetes", 0, "nuevo", 45900, 30000, 2, 4, False, True),
    ("PEL-006", "Peluche conejo pequeño 25 cm", "Peluches", 1, "nuevo", 9900, 5500, 20, 6, False, True),
    ("JUG-007", "Pista de autos con loop usada", "Juguetes", 0, "usado", 17900, 10000, 3, 1, False, True),
    ("COL-008", "Moneda antigua réplica coleccionable", "Coleccionables", 2, "reacondicionado", 12900, 7000, 1, 0, True, True),
    ("MES-009", "Mesa de juego doble cara con fichas", "Mesas y juegos", 0, "nuevo", 39900, 25000, 4, 2, False, True),
    ("CON-010", "Set de bloques grandes 200 piezas", "Construcción", 4, "nuevo", 27900, 16000, 10, 3, False, True),
    ("JUG-011", "Muñeca articulada 45 cm", "Juguetes", 0, "nuevo", 22900, 13000, 1, 3, False, True),
    ("PEL-012", "Peluche panda mediano usado", "Peluches", 1, "usado", 14900, 8000, 6, 2, False, True),
    ("COL-013", "Figura anime edición limitada", "Coleccionables", 2, "nuevo", 89900, 60000, 1, 0, True, True),
    ("JUG-014", "Pelota de fútbol tamaño real", "Juguetes", 0, "nuevo", 15900, 9000, 12, 4, False, True),
    ("ACC-015", "Mochila escolar con personaje", "Accesorios", 3, "nuevo", 18900, 10000, 7, 2, False, True),
    ("CON-016", "Robot de construcción armar y desarmar", "Construcción", 4, "nuevo", 32900, 20000, 5, 2, False, True),
    ("PEL-017", "Peluche león pequeño", "Peluches", 1, "nuevo", 8900, 5000, 15, 5, False, True),
    ("JUG-018", "Camión de bomberos con luces usado", "Juguetes", 0, "usado", 26900, 15000, 1, 0, True, False),
    ("COL-019", "Lámina coleccionable firmada", "Coleccionables", 2, "reacondicionado", 45900, 28000, 1, 0, True, False),
    ("MES-020", "Juego de mesa clásico usado", "Mesas y juegos", 0, "usado", 16900, 9000, 0, 2, False, True),
    ("JUG-021", "Dinosaurio T-Rex gigante", "Juguetes", 0, "nuevo", 34900, 21000, 5, 2, False, True),
    ("PEL-022", "Set de peluches pequeños x3", "Peluches", 1, "nuevo", 24900, 14000, 6, 2, False, False),
    ("COL-023", "Rompecabezas coleccionista 1000 piezas", "Coleccionables", 3, "nuevo", 29900, 18000, 3, 1, False, True),
    ("JUG-024", "Tren eléctrico con vías usado", "Juguetes", 0, "usado", 31900, 19000, 1, 0, True, True),
    ("ACC-025", "Gorro y bufanda de personaje", "Accesorios", 3, "nuevo", 7900, 4000, 18, 6, False, True),
    ("CON-026", "Kit de ciencias para niños", "Construcción", 4, "nuevo", 21900, 12000, 8, 3, False, False),
    ("MES-027", "Juego de mesa moderno", "Mesas y juegos", 0, "nuevo", 25900, 15000, 5, 2, False, True),
    ("PEL-028", "Peluche delfín de playa", "Peluches", 1, "nuevo", 11900, 6500, 9, 3, False, True),
    ("JUG-029", "Scooter infantil plegable", "Juguetes", 0, "nuevo", 42900, 27000, 3, 1, False, False),
    ("COL-030", "Sobre sorpresa de cartas coleccionables", "Coleccionables", 2, "nuevo", 5900, 3000, 1, 0, True, True),
    ("ACC-031", "Botella térmica infantil", "Accesorios", 3, "nuevo", 9900, 5000, 14, 5, False, True),
    ("JUG-032", "Casa de muñecas con muebles usada", "Juguetes", 0, "usado", 54900, 35000, 1, 0, True, False),
    ("CON-033", "Set grande de imanes artísticos", "Construcción", 4, "nuevo", 18900, 10000, 6, 2, False, True),
    ("PEL-034", "Peluche tiburón grande artesanal", "Peluches", 1, "nuevo", 27900, 16000, 1, 0, True, False),
    ("COL-035", "Estatuilla de videojuego reacondicionada", "Coleccionables", 2, "reacondicionado", 39900, 24000, 1, 0, True, True),
    ("JUG-036", "Pista de canicas marble run usada", "Juguetes", 0, "usado", 19900, 11000, 1, 0, True, False),
    ("ACC-037", "Cartuchera coleccionable", "Accesorios", 3, "nuevo", 6900, 3500, 22, 8, False, True),
    ("MES-038", "Juego de mesa premium", "Mesas y juegos", 4, "nuevo", 79900, 52000, 5, 1, False, False),
    ("COL-039", "Lámpara coleccionable LED", "Coleccionables", 2, "nuevo", 24900, 14000, 5, 2, False, True),
    ("JUG-040", "Figura escala grande 1:6", "Juguetes", 0, "nuevo", 89900, 58000, 1, 0, True, True),
]

CATEGORIAS = ["Juguetes", "Peluches", "Coleccionables", "Mesas y juegos", "Construcción", "Accesorios"]
PROVEEDORES = [
    ("Juguetes del Sur SPA", "Ventas mayoristas de juguetes"),
    ("Distribuidora Andina", "Peluches y productos de tela"),
    ("Colección Conce", "Coleccionables importados"),
    ("Importadora Pacífico", "Accesorios y escolares"),
    ("Taller Rejuega Ltda", "Juegos de mesa y construcción"),
]

# Productos que quedan bajo el mínimo (para las alertas del tablero).
BAJO_MINIMO = {"JUG-005", "JUG-011", "MES-020"}
# Con stock pero sin ninguna venta en 60 días (stock muerto, §12: exactamente 4).
SIN_VENTAS_60_DIAS = {"ACC-015", "COL-039", "JUG-021", "PEL-028"}


class Command(BaseCommand):
    help = "Carga los datos de demostración del negocio JuegaConce (plan.md §12)."

    def handle(self, *args, **opciones):
        if Negocio.objects.filter(token=TOKEN).exists():
            self.stdout.write("Los datos de demostración ya existen.")
            return

        aleatorio = random.Random(2026)  # semilla fija: demo reproducible

        with transaction.atomic():
            negocio = Negocio.objects.create(nombre="JuegaConce", token=TOKEN, color="#0E2841")

            dueno = Usuario.objects.create_user(
                email="dueno@juegaconce.cl",
                nombre="Dueño JuegaConce",
                password=CONTRASENA_DEMO,
                negocio=negocio,
                rol="admin",
            )
            vendedor = Usuario.objects.create_user(
                email="vendedor@juegaconce.cl",
                nombre="Vendedor JuegaConce",
                password=CONTRASENA_DEMO,
                negocio=negocio,
                rol="vendedor",
            )

            categorias = {
                nombre: Categoria.objects.create(negocio=negocio, nombre=nombre) for nombre in CATEGORIAS
            }
            proveedores = [
                Proveedor.objects.create(
                    negocio=negocio, nombre=nombre, notas=notas
                )
                for nombre, notas in PROVEEDORES
            ]

            productos = {}
            for sku, nombre, cat, prov, condicion, precio, costo, stock, minimo, unica, pub in PRODUCTOS:
                producto = Producto.objects.create(
                    negocio=negocio,
                    categoria=categorias[cat],
                    proveedor=proveedores[prov],
                    sku=sku,
                    nombre=nombre,
                    condicion=condicion,
                    precio_venta=precio,
                    costo=costo,
                    stock=stock,
                    stock_minimo=minimo,
                    pieza_unica=unica,
                    publicado=pub,
                )
                productos[sku] = producto
                if stock > 0:
                    # Saldo inicial sin venta asociada; las ventas generan sus propias salidas.
                    Movimiento.objects.create(
                        negocio=negocio,
                        producto=producto,
                        tipo="entrada",
                        cantidad=stock,
                        costo_unitario=costo,
                        motivo="Stock inicial de demostración",
                        usuario=dueno,
                    )

            ventas = self._crear_ventas(negocio, dueno, productos, aleatorio)
            self._repartir_fechas(ventas, negocio)
            venta_anulada = self._crear_y_anular_venta(negocio, dueno, vendedor, productos, aleatorio)

        publicados = sum(p.publicado for p in productos.values())
        unicas = sum(p.pieza_unica for p in productos.values())
        self.stdout.write(
            self.style.SUCCESS(
                f"Demo creada: {len(productos)} productos ({unicas} piezas únicas, "
                f"{publicados} publicados), {len(CATEGORIAS)} categorías, "
                f"{len(PROVEEDORES)} proveedores y {len(ventas) + 1} ventas "
                f"(1 anulada). Usuarios: dueno@juegaconce.cl y vendedor@juegaconce.cl "
                f"— contraseña {CONTRASENA_DEMO}. Venta anulada: {venta_anulada.folio}."
            )
        )

    # ------------------------------------------------------------------

    def _crear_ventas(self, negocio, dueno, productos, aleatorio):
        """Crea 24 ventas repartidas en los últimos 30 días (la anulada se agrega aparte).

        Garantiza las alertas del §12: todo producto con stock (salvo
        `SIN_VENTAS_60_DIAS`) tiene al menos una venta confirmada en el período,
        y ningún producto queda en o bajo su mínimo salvo los de `BAJO_MINIMO`.
        """
        # Venden todos los productos con stock, publicados o no (el vendedor puede
        # vender cualquier artículo); así el único stock muerto es el previsto.
        pool = [
            sku
            for sku, p in productos.items()
            if p.stock > 0 and sku not in SIN_VENTAS_60_DIAS
        ]
        disponibles = {sku: productos[sku].stock for sku in pool}

        # Un ítem por producto del pool (garantiza cobertura) + extras aleatorios.
        cola = list(pool)
        cola += [aleatorio.choice(pool) for _ in range(42 - len(cola))]
        aleatorio.shuffle(cola)

        # Primero se resuelve qué se puede vender en cada aparición de la cola,
        # respetando el piso (mínimo + 1) y que la pieza única solo vende 1.
        # Así ninguna venta queda con carrito vacío y todos los productos del
        # pool se venden al menos una vez (sin stock muerto de más).
        pendientes = []
        for sku in cola:
            producto = productos[sku]
            piso = 0 if sku in BAJO_MINIMO else producto.stock_minimo + 1
            if producto.pieza_unica:
                cantidad = 1 if disponibles[sku] > 0 else 0
            else:
                cantidad = min(2, disponibles[sku] - piso)
            if cantidad <= 0:
                continue
            pendientes.append({"producto_id": producto.pk, "cantidad": cantidad})
            disponibles[sku] -= cantidad

        # Tamaños de venta entre 1 y 3 que suman exactamente len(pendientes).
        tamanos = [1] * 24
        extras = len(pendientes) - 24
        while extras > 0:
            i = aleatorio.randrange(24)
            if tamanos[i] < 3:
                tamanos[i] += 1
                extras -= 1
        aleatorio.shuffle(tamanos)

        ventas = []
        indice = 0
        for i, tamano in enumerate(tamanos):
            dias_atras = 29 - i  # del día 29 al día 6 atrás
            canal = CANALES[i % len(CANALES)]
            items = pendientes[indice : indice + tamano]
            indice += tamano

            venta = registrar_venta(negocio=negocio, usuario=dueno, canal=canal, items=items)
            ventas.append((venta, dias_atras))
        return ventas

    def _repartir_fechas(self, ventas, negocio):
        """Ajusta fecha de la venta y de sus movimientos (Movimiento es inmutable: update)."""
        for venta, dias_atras in ventas:
            fecha = timezone.now() - timedelta(days=dias_atras)
            venta.fecha = fecha  # auto_now_add ignora esto; por eso se usa update()
            type(venta).objects.filter(pk=venta.pk).update(fecha=fecha)
            Movimiento.objects.filter(negocio=negocio, referencia=venta.folio).update(creado_en=fecha)
            for item in venta.items.all():
                Producto.objects.filter(pk=item.producto_id).update(ultimo_movimiento=fecha)

    def _crear_y_anular_venta(self, negocio, dueno, vendedor, productos, aleatorio):
        """Una venta del día, creada por el vendedor y anulada (queda con stock repuesto)."""
        sku = "JUG-014"  # producto con stock disponible
        venta = registrar_venta(
            negocio=negocio,
            usuario=vendedor,
            canal="tienda",
            items=[{"producto_id": productos[sku].pk, "cantidad": 1}],
        )
        anular_venta(venta=venta, usuario=dueno)
        return venta