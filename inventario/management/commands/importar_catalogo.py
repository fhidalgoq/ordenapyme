"""Importador de catálogo desde CSV (plan.md §9, RN-14).

Uso:
    python manage.py importar_catalogo --archivo datos/ejemplo.csv --negocio 1 [--dry-run]

Lee todo como texto con pandas y valida fila por fila. Si hay cualquier error
no se escribe nada en la base (RN-14), se genera `datos/rechazos.csv` y el
comando sale con código 1.
"""

import re
from pathlib import Path

import pandas as pd
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from cuentas.models import Negocio
from inventario.models import Categoria, Proveedor, Producto
from ventas.models import Auditoria

COLUMNAS = [
    "sku",
    "nombre",
    "categoria",
    "proveedor",
    "condicion",
    "precio_venta",
    "costo",
    "stock",
    "stock_minimo",
    "pieza_unica",
    "publicado",
    "descripcion",
]

_ENTERO = re.compile(r"^\d+$")
_BOOLEANOS = {"si": True, "no": False, "true": True, "false": False, "1": True, "0": False}
_CONDICIONES = {"nuevo", "usado", "reacondicionado"}
_RUTA_RECHAZOS = Path("datos") / "rechazos.csv"


class Command(BaseCommand):
    help = "Importa productos desde un CSV al catálogo de un negocio (plan.md §9)."

    def add_arguments(self, parser):
        parser.add_argument("--archivo", required=True, help="Ruta del archivo CSV a importar.")
        parser.add_argument(
            "--negocio", type=int, default=None, help="ID del negocio destino (opcional si hay uno solo)."
        )
        parser.add_argument(
            "--dry-run", action="store_true", help="Valida el archivo sin escribir nada en la base."
        )

    def handle(self, *args, **opciones):
        ruta = Path(opciones["archivo"])
        if not ruta.is_file():
            raise CommandError(f"No existe el archivo: {ruta}")

        negocio = self._resolver_negocio(opciones["negocio"])
        df = pd.read_csv(ruta, dtype=str, keep_default_na=False, encoding="utf-8-sig")

        # §9.1 — encabezados exactos; si falta o sobra uno, aborta sin escribir.
        faltantes = [c for c in COLUMNAS if c not in df.columns]
        sobrantes = [c for c in df.columns if c not in COLUMNAS]
        if faltantes or sobrantes:
            detalle = []
            if faltantes:
                detalle.append(f"faltan las columnas: {', '.join(faltantes)}")
            if sobrantes:
                detalle.append(f"sobran las columnas: {', '.join(sobrantes)}")
            raise CommandError("El encabezado del archivo no coincide con el formato esperado. " + "; ".join(detalle))

        # §9.2 — valida todas las filas y acumula errores (linea, motivo, contenido).
        errores = []
        filas_validas = []
        skus_vistos: dict[str, int] = {}
        for indice, fila in df.iterrows():
            linea = indice + 2  # la primera línea del archivo son los encabezados
            resultado, error = self._validar_fila(fila, skus_vistos, linea)
            if error is not None:
                errores.append((linea, error, ",".join(str(fila[c]) for c in COLUMNAS)))
            else:
                filas_validas.append(resultado)

        # §9.3 — con cualquier error no se escribe nada (RN-14), sale con código 1.
        if errores:
            self._escribir_rechazos(errores)
            for linea, motivo, _ in errores[:20]:
                self.stderr.write(f"Línea {linea}: {motivo}")
            raise CommandError(
                f"La importación se canceló: {len(errores)} fila(s) con error. "
                f"Detalle completo en {_RUTA_RECHAZOS}."
            )

        # §9.4 y §9.5 — escribe en una sola transacción (o simula con --dry-run).
        if opciones["dry_run"]:
            creados = actualizados = 0
            for fila in filas_validas:
                existe = Producto.objects.filter(negocio=negocio, sku=fila["sku"]).exists()
                if existe:
                    actualizados += 1
                else:
                    creados += 1
            self.stdout.write(
                f"Simulación completada (no se escribió nada): {creados} producto(s) por crear "
                f"y {actualizados} por actualizar."
            )
            return

        with transaction.atomic():
            creados = actualizados = 0
            for fila in filas_validas:
                if self._escribir_fila(negocio, fila):
                    creados += 1
                else:
                    actualizados += 1

            Auditoria.objects.create(
                usuario=None,
                accion="importar_catalogo",
                entidad="Producto",
                datos={
                    "archivo": str(ruta),
                    "creados": creados,
                    "actualizados": actualizados,
                },
            )

        self.stdout.write(self.style.SUCCESS(f"Importación terminada: {creados} creado(s) y {actualizados} actualizado(s)."))

    # ------------------------------------------------------------------
    # Validación fila por fila (§9.2)
    # ------------------------------------------------------------------

    def _validar_fila(self, fila, skus_vistos: dict[str, int], linea: int):
        """Devuelve (datos_validados, None) o (None, motivo_de_error)."""
        sku = fila["sku"].strip()
        if not sku:
            return None, "El SKU no puede estar vacío."
        if len(sku) > 40:
            return None, f"El SKU supera los 40 caracteres ({len(sku)})."
        if sku in skus_vistos:
            return None, f"SKU duplicado en el archivo (ya aparece en la línea {skus_vistos[sku]})."

        nombre = fila["nombre"].strip()
        if not nombre:
            return None, "El nombre es obligatorio."
        if len(nombre) > 160:
            return None, f"El nombre supera los 160 caracteres ({len(nombre)})."

        condicion = fila["condicion"].strip().lower() or "nuevo"
        if condicion not in _CONDICIONES:
            return None, f"Condición inválida: «{fila['condicion']}» (use nuevo, usado o reacondicionado)."

        precio_venta = self._entero(fila["precio_venta"], obligatorio=True)
        if precio_venta is None:
            return None, "El precio de venta es obligatorio y debe ser un entero sin puntos ni símbolos."

        costo = self._entero(fila["costo"])
        if costo is None:
            return None, f"El costo debe ser un entero sin puntos ni símbolos (recibido: «{fila['costo']}»)."

        stock = self._entero(fila["stock"])
        if stock is None:
            return None, f"El stock debe ser un entero sin puntos ni símbolos (recibido: «{fila['stock']}»)."

        stock_minimo = self._entero(fila["stock_minimo"])
        if stock_minimo is None:
            return None, f"El stock mínimo debe ser un entero sin puntos ni símbolos (recibido: «{fila['stock_minimo']}»)."

        pieza_unica = self._booleano(fila["pieza_unica"], columna="pieza única")
        if pieza_unica is None:
            return None, f"Valor de pieza única inválido: «{fila['pieza_unica']}» (use si/no, true/false o 1/0)."

        publicado = self._booleano(fila["publicado"], columna="publicado")
        if publicado is None:
            return None, f"Valor de publicado inválido: «{fila['publicado']}» (use si/no, true/false o 1/0)."

        if pieza_unica and stock > 1:
            return None, "Una pieza única solo puede tener stock 0 o 1."

        skus_vistos[sku] = linea
        datos = {
            "sku": sku,
            "nombre": nombre,
            "categoria": fila["categoria"].strip(),
            "proveedor": fila["proveedor"].strip(),
            "condicion": condicion,
            "precio_venta": precio_venta,
            "costo": costo if costo is not None else 0,
            "stock": stock if stock is not None else 0,
            "stock_minimo": stock_minimo if stock_minimo is not None else 0,
            "pieza_unica": pieza_unica,
            "publicado": publicado,
            "descripcion": fila["descripcion"].strip(),
        }
        # Regla del modelo: una pieza única no tiene stock mínimo.
        if datos["pieza_unica"]:
            datos["stock_minimo"] = 0
        return datos, None

    @staticmethod
    def _entero(valor: str, obligatorio: bool = False):
        """Convierte texto a entero; devuelve None si es inválido (o vacío y no obligatorio)."""
        valor = valor.strip()
        if not valor:
            return -1 if obligatorio else 0
        if not _ENTERO.match(valor):
            return None
        return int(valor)

    @staticmethod
    def _booleano(valor: str, columna: str):
        clave = valor.strip().lower()
        if clave in _BOOLEANOS:
            return _BOOLEANOS[clave]
        return None

    # ------------------------------------------------------------------
    # Escritura (§9.4 y §9.8)
    # ------------------------------------------------------------------

    def _escribir_fila(self, negocio: Negocio, fila: dict) -> bool:
        """Crea o actualiza un producto. Devuelve True si lo creó, False si lo actualizó."""
        categoria = None
        if fila["categoria"]:
            categoria, _ = Categoria.objects.get_or_create(negocio=negocio, nombre=fila["categoria"])
        proveedor = None
        if fila["proveedor"]:
            proveedor, _ = Proveedor.objects.get_or_create(negocio=negocio, nombre=fila["proveedor"])

        producto = Producto.objects.filter(negocio=negocio, sku=fila["sku"]).first()
        if producto is None:
            # §9.8 — el stock del archivo es el saldo inicial; no genera Movimiento.
            datos = {clave: valor for clave, valor in fila.items() if clave not in ("categoria", "proveedor")}
            Producto.objects.create(
                negocio=negocio,
                categoria=categoria,
                proveedor=proveedor,
                **datos,
            )
            return True

        # §9.8 — un producto existente NO cambia de stock por la importación.
        producto.nombre = fila["nombre"]
        producto.categoria = categoria
        producto.proveedor = proveedor
        producto.condicion = fila["condicion"]
        producto.precio_venta = fila["precio_venta"]
        producto.costo = fila["costo"]
        producto.stock_minimo = fila["stock_minimo"]
        producto.pieza_unica = fila["pieza_unica"]
        producto.publicado = fila["publicado"]
        producto.descripcion = fila["descripcion"]
        producto.save()
        return False

    def _escribir_rechazos(self, errores) -> None:
        """Genera datos/rechazos.csv con (linea, motivo, contenido)."""
        _RUTA_RECHAZOS.parent.mkdir(parents=True, exist_ok=True)
        with open(_RUTA_RECHAZOS, "w", encoding="utf-8", newline="") as archivo:
            archivo.write("linea,motivo,contenido\n")
            for linea, motivo, contenido in errores:
                contenido = contenido.replace('"', '""')
                archivo.write(f'{linea},"{motivo}","{contenido}"\n')

    # ------------------------------------------------------------------
    # Selección de negocio (§9.6)
    # ------------------------------------------------------------------

    def _resolver_negocio(self, id_negocio):
        negocios = Negocio.objects.all()
        if id_negocio is not None:
            try:
                return negocios.get(pk=id_negocio)
            except Negocio.DoesNotExist:
                raise CommandError(f"No existe el negocio con ID {id_negocio}.")
        if negocios.count() == 1:
            return negocios.first()
        raise CommandError(
            "Hay más de un negocio registrado: indique el destino con --negocio <id>."
        )