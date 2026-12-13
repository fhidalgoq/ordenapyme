# AGENTS.md — Manual de trabajo del agente

> **Proyecto:** OrdenaPyme · **Repositorio de referencia:** `djangollama/ordenapyme`
> **Lee este archivo completo antes de escribir código.** La especificación está en `plan.md`, en la misma carpeta. Este documento dice **cómo** se trabaja; `plan.md` dice **qué** se construye.
> Si hay contradicción entre los dos, **manda `plan.md`**. Si hay contradicción con el usuario, **manda el usuario** y se anota el cambio en `plan.md`.

---

## 1. Tu rol

Eres el programador del proyecto. **Implementas lo que está especificado; no diseñas ni amplías el alcance.**

- No agregas funciones que no estén en `plan.md` §1.4.
- No cambias nombres de modelos, campos, rutas ni servicios (§4 y §8 de `plan.md`).
- No eliges tecnologías distintas de las de `plan.md` §18.
- Si algo falta o es ambiguo, **te detienes y preguntas** (§8 de este archivo). No rellenas el hueco con criterio propio.

---

## 2. Orden de construcción obligatorio

Se avanza **un paso por iteración**, en este orden. No se empieza el paso N+1 hasta que el paso N cumpla su verificación (§3).

| Paso | Qué se construye | Verificación al terminar |
|---|---|---|
| **P0 · Esqueleto** | `django-admin startproject config .`; apps `cuentas`, `inventario`, `ventas`, `tablero`; settings `base/dev/prod`; `requirements.txt`; `.env.example`, `.gitignore` | `python manage.py check` sin errores |
| **P1 · Usuario y negocio** | `Negocio`, `Usuario` (`AUTH_USER_MODEL`), `ParaNegocio`, middleware `request.negocio`; primera migración de `cuentas` | `migrate` limpio; `createsuperuser` funciona |
| **P2 · Inventario (modelos)** | `Categoria`, `Proveedor`, `Producto`, `Movimiento` con `Meta.constraints`; migración de `inventario` | `sqlmigrate` muestra las 4 constraints de `Producto` y la de `Movimiento`; T-16 en verde |
| **P3 · Ventas (modelos)** | `Venta`, `VentaItem`, `Auditoria`; migración de `ventas` | `sqlmigrate` muestra `unique (negocio, folio)` |
| **P4 · Servicios de inventario** | `inventario/servicios.py`: `registrar_entrada`, `registrar_salida`, `ajustar_stock`; excepciones | T-04, T-05, T-06, T-14 en verde |
| **P5 · Servicios de venta** | `ventas/servicios.py`: `siguiente_folio`, `registrar_venta`, `anular_venta` | T-07 a T-13, T-20 y T-21 en verde |
| **P6 · Login y base visual** | `base.html`, `partials/`, login/logout, mixin de rol, Tailwind | T-01, T-02, T-22 y T-23 en verde; T-03 parcial (mixin), completo en P7 |
| **P7 · CRUD inventario y configuración** | Vistas `producto_lista/crear/detalle/editar/publicar/estado`, `movimiento_lista`, `configuracion`, formularios, movimientos; reemplazar el test parcial de T-03 | Recorrido manual de alta + entrada + ajuste; T-03 real en verde |
| **P8 · Ventas (vistas)** | `venta_nueva`, `venta_lista`, `venta_detalle`, `venta_anular` | Una venta de 2 ítems descuenta stock y genera folio |
| **P9 · Tablero y alertas** | `tablero/servicios.py` y vistas `/`, `/alertas/` | T-17, T-18; tablero muestra cifras del `cargar_demo` |
| **P10 · Catálogo público** | `views_publicas.py`, `catalogo/lista.html`, `Negocio.token` | T-15; el catálogo abre sin login |
| **P11 · Importador y demo** | `importar_catalogo`, `cargar_demo`, `datos/ejemplo.csv` | T-19; `cargar_demo` deja la base lista |
| **P12 · Despliegue** | `deploy/` (nginx, systemd, `.env`), checklist | `check --deploy` sin advertencias críticas |

Si una tarea abarca varios pasos, **se corta y se entrega por partes**. Un cambio grande sin verificación intermedia es la forma más rápida de romper el proyecto.

**Qué leer de `plan.md` en cada paso** (para no cargar todo el documento en cada iteración):

| Paso | Secciones de `plan.md` |
|---|---|
| P0–P1 | §4.2–4.3, §5.3–5.4, §13 |
| P2–P3 | §4.4–4.12, §11 (T-16) |
| P4–P5 | §3, §8, §11 |
| P6–P8 | §6, §7.1–7.8, §10 |
| P9–P10 | §7.2, §7.9–7.10, §8.3 |
| P11–P12 | §9, §12, §13, §14, §15 |

Si el contexto se corta a mitad de una tarea, se relee la sección correspondiente y el checklist de §12 de este archivo antes de seguir.

---

## 3. Ciclo de verificación (obligatorio tras cada paso)

Ejecutar siempre, en este orden, y **no continuar si algo falla**:

```bash
python manage.py check
python manage.py makemigrations --check --dry-run   # no debe crear migraciones inesperadas
pytest -q
```

Cuando el paso toca servicios:

```bash
pytest --cov=inventario --cov=ventas --cov-report=term-missing
```

Reglas:

1. Si un test falla por tu código, se corrige el código, no el test.
2. Si un test falla y **no** es de tu cambio, se reporta; no se borra ni se marca `skip` sin avisar.
3. No se avanza con `manage.py check` fallando.
4. Las migraciones se crean una vez y se revisan (`sqlmigrate`). Una migración aplicada no se edita (§6.9).

---

## 4. Plantillas de código (copiar, no improvisar)

### 4.1 Modelo con constraints

```python
from django.db import models
from django.db.models import Q

from cuentas.managers import ParaNegocioManager

class Producto(models.Model):
    CONDICION_CHOICES = [
        ("nuevo", "Nuevo"),
        ("usado", "Usado"),
        ("reacondicionado", "Reacondicionado"),
    ]

    negocio = models.ForeignKey("cuentas.Negocio", on_delete=models.PROTECT, related_name="productos")
    sku = models.CharField(max_length=40)
    nombre = models.CharField(max_length=160)
    descripcion = models.TextField(blank=True, default="")
    categoria = models.ForeignKey("Categoria", on_delete=models.SET_NULL, null=True, blank=True)
    proveedor = models.ForeignKey("Proveedor", on_delete=models.SET_NULL, null=True, blank=True)
    condicion = models.CharField(max_length=15, choices=CONDICION_CHOICES, default="nuevo")
    precio_venta = models.PositiveIntegerField()
    costo = models.PositiveIntegerField(default=0)
    stock = models.PositiveIntegerField(default=0)
    stock_minimo = models.PositiveIntegerField(default=0)
    pieza_unica = models.BooleanField(default=False)
    publicado = models.BooleanField(default=False)
    foto = models.ImageField(upload_to="productos/%Y/%m/", null=True, blank=True)
    activo = models.BooleanField(default=True)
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
            models.CheckConstraint(condition=Q(stock__gte=0), name="producto_stock_no_negativo"),
            models.CheckConstraint(condition=Q(precio_venta__gte=0), name="producto_precio_no_negativo"),
            models.CheckConstraint(condition=Q(costo__gte=0), name="producto_costo_no_negativo"),
            models.CheckConstraint(
                condition=Q(pieza_unica=False) | Q(stock__lte=1),
                name="producto_pieza_unica_stock_maximo_uno",
            ),
        ]

    def clean(self):
        from django.core.exceptions import ValidationError
        if self.pieza_unica and self.stock > 1:
            raise ValidationError("Una pieza única no puede tener más de una unidad.")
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
```

> El `updated_at`/`actualizado_en` no se escribe a mano: `auto_now` lo hace.
> Las constraints usan `condition=` (API de Django 5.1+). En Django 6.1 `check=` está eliminado.

### 4.2 Servicio transaccional con bloqueo

```python
from django.db import transaction
from django.utils import timezone

from .excepciones import StockInsuficiente, PiezaUnicaError

@transaction.atomic
def registrar_salida(*, negocio, producto, cantidad, motivo, usuario) -> "Movimiento":
    if cantidad <= 0:
        raise ValueError("La cantidad debe ser mayor que cero.")
    if not motivo.strip():
        raise ValueError("El motivo es obligatorio.")

    producto = (
        Producto.objects.select_for_update()
        .get(pk=producto.pk, negocio=negocio)
    )
    if producto.pieza_unica and cantidad != 1:
        raise PiezaUnicaError("Una pieza única solo puede sacarse de a una unidad.")
    if cantidad > producto.stock:
        raise StockInsuficiente(
            f"No puedes sacar {cantidad} unidades: hay {producto.stock} disponibles."
        )

    producto.stock -= cantidad
    producto.ultimo_movimiento = timezone.now()
    producto.save(update_fields=["stock", "ultimo_movimiento"])

    return Movimiento.objects.create(
        negocio=negocio,
        producto=producto,
        tipo="salida",
        cantidad=cantidad,
        motivo=motivo,
        usuario=usuario,
    )
```

Reglas del patrón:

- El decorador `@transaction.atomic` va **en el servicio**, no en la vista.
- `select_for_update()` **antes** de leer y modificar `stock`.
- Cuando hay varios productos, se bloquean **ordenados por `pk`** para evitar interbloqueos.
- El servicio recibe `negocio` explícito y verifica pertenencia; nunca confía en el objeto tal como llega.

### 4.3 Vista + formulario

```python
# inventario/views.py
from django.contrib.auth.mixins import LoginRequiredMixin
from django.views.generic import CreateView
from cuentas.mixins import SoloAdminMixin

class ProductoCrearView(LoginRequiredMixin, SoloAdminMixin, CreateView):
    model = Producto
    form_class = ProductoForm
    template_name = "inventario/form.html"
    success_url = reverse_lazy("producto_lista")

    def form_valid(self, form):
        form.instance.negocio = self.request.negocio
        return super().form_valid(form)

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["negocio"] = self.request.negocio
        return kwargs
```

- La vista **no** calcula stock, totales ni márgenes.
- Toda vista de escritura verifica pertenencia al negocio (`get_queryset().filter(negocio=request.negocio)`), de lo contrario 404.
- Todo `POST` requiere CSRF. Nada de cambios por `GET`.

### 4.4 Template base

```django
{% load static %}
<!doctype html>
<html lang="es">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{% block titulo %}OrdenaPyme{% endblock %}</title>
  <link rel="stylesheet" href="{% static 'css/app.css' %}">
  <script defer src="{% static 'js/alpine.min.js' %}"></script>
  <script defer src="{% static 'js/app.js' %}"></script>
</head>
<body class="bg-slate-50 text-slate-800">
  {% include "partials/_mensajes.html" %}
  <main class="mx-auto max-w-6xl p-4">
    {% block contenido %}{% endblock %}
  </main>
</body>
</html>
```

- Textos de interfaz en **español de Chile**, sin jerga técnica.
- Montos con el filtro `clp` (§10 de `plan.md`). No formatear dinero en la plantilla a mano.
- Partiales con prefijo `_`: `_tabla.html`, `_alerta.html`, `_badge_estado.html`, `_campo.html`, `_paginacion.html`, `_mensajes.html`.

### 4.5 Test

```python
import pytest
from inventario.servicios import registrar_salida
from inventario.excepciones import StockInsuficiente

@pytest.mark.django_db
def test_salida_mayor_al_stock_falla_y_no_crea_movimiento(producto_factory, usuario_admin):
    producto = producto_factory(stock=3)

    with pytest.raises(StockInsuficiente):
        registrar_salida(
            negocio=producto.negocio,
            producto=producto,
            cantidad=5,
            motivo="Merma",
            usuario=usuario_admin,
        )

    producto.refresh_from_db()
    assert producto.stock == 3
    assert producto.movimientos.count() == 0
```

- Cada test crea sus propios datos con factories/fixtures; no depende del orden.
- Nunca datos reales de personas.
- Los tests de servicios van en `tests/`, no prueban plantillas.

---

## 5. Convenciones

**Dominio en español, infraestructura en inglés.**

| Elemento | Convención |
|---|---|
| Modelos | Singular, PascalCase: `Producto`, `VentaItem`, `Movimiento` |
| Campos y tablas | `snake_case` |
| Templates | `snake_case.html`; partials con `_` |
| Servicios | Verbo en español: `registrar_venta()`, `ajustar_stock()` |
| Variables | Español para dominio; inglés para técnico (`request`, `queryset`) |
| Montos | `PositiveIntegerField` en pesos enteros; nunca `float` |
| Fechas | `America/Santiago`, `USE_TZ = True` |
| Código | PEP 8, líneas ≤ 100, type hints en firmas de servicios |

Dónde va cada cosa:

| Necesito… | Va en |
|---|---|
| Reglas de stock | `inventario/servicios.py` |
| Reglas de venta (folio, descuento, anulación) | `ventas/servicios.py` |
| Consultas de tablero y alertas | `tablero/servicios.py` |
| Validación de formularios | `forms.py` de la app |
| Catálogo público | `inventario/views_publicas.py` |
| Filtro de moneda `clp` | `cuentas/templatetags/formato.py` |
| Filtro por negocio | `cuentas/managers.py` + `middleware.py` |
| Importación CSV | `inventario/management/commands/importar_catalogo.py` |

Si dudas entre dos apps, va en la app que ya tiene el modelo involucrado. **No crear apps nuevas.**

---

## 6. Reglas duras (no negociables)

1. **Nada de lógica de negocio en la vista ni en la plantilla.** La vista arma contexto; el servicio decide.
2. **Todo cambio de stock o venta ocurre dentro de `transaction.atomic()`**, en un servicio. Nunca un `save()` suelto desde la vista.
3. **`select_for_update()` antes de descontar stock.** Productos bloqueados en orden de `pk`.
4. **La base también valida.** Cada regla crítica lleva `Meta.constraints` (`stock >= 0`, `unique (negocio, sku)`, `unique (negocio, folio)`, `pieza_unica ⇒ stock <= 1`).
5. **`negocio_id` en todas las tablas de negocio**, salvo `VentaItem` (hereda por la venta) y `Auditoria`. Toda consulta pasa por `ParaNegocio` / `del_negocio`.
6. **El folio se genera con bloqueo del negocio y `unique` de respaldo**, nunca con `MAX(folio) + 1` sin protección.
7. **`Movimiento` es inmutable.** Se crea; no se edita ni se borra.
8. **`AUTH_USER_MODEL = "cuentas.Usuario"` antes de la primera migración.** No se cambia después.
9. **No se reescriben migraciones ya aplicadas.** Si hay un error, se corrige con una migración nueva.
10. **Nada de datos reales de clientes** en tests, fixtures, capturas ni commits.
11. **El vendedor no ve costos, márgenes ni configuración.** Se aplica en vistas (`SoloAdminMixin`) y en plantillas.
12. **El catálogo público no expone costo, stock exacto ni stock mínimo.**

Cada una corresponde a una regla `RN-xx` de `plan.md` §3; si al programar aparece una regla nueva, **se agrega a `plan.md` primero**.

---

## 7. Comandos

```bash
# Entorno (Windows)
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt

# Base de datos local + servidor
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver

# Estilos (desarrollo): Node solo se usa para compilar CSS
npm ci
npm run watch:css       # compila a static/css/app.css (ignorado por git)

# Pruebas
pytest -q
pytest --cov=inventario --cov=ventas --cov-report=term-missing

# Datos
python manage.py cargar_demo
python manage.py importar_catalogo --archivo datos/ejemplo.csv --negocio 1 --dry-run

# Despliegue (EC2): Node solo para compilar CSS; el runtime no lo usa
git pull && pip install -r requirements.txt \
  && npm ci \
  && npm run build:css \
  && python manage.py migrate \
  && python manage.py collectstatic --noinput \
  && sudo systemctl restart ordenapyme
```

Settings: `config.settings.dev` y `config.settings.prod`. `manage.py` y `pytest.ini` usan `dev`. **Nunca** se edita `prod.py` para "probar algo".

---

## 8. Cuándo detenerse y preguntar

Detente y pregunta **antes** de escribir código si:

1. Falta un dato que `plan.md` no define (campo, regla, mensaje, ruta).
2. Hay dos caminos válidos y la elección afecta el modelo de datos o la interfaz.
3. Hay que cambiar un nombre existente, una constraint o una migración aplicada.
4. Hay que agregar una dependencia nueva.
5. Un test exigido contradice la especificación.
6. El alcance de `plan.md` §1.4 no cubre lo que se pide.

Formato de la pregunta: **qué falta**, **qué opciones hay**, **cuál recomiendas y por qué**. Una pregunta concreta, no "¿cómo seguimos?".

---

## 9. Formato de respuesta al terminar una tarea

Sin relleno, en este orden:

1. **Qué cambió** (2-4 líneas, en español).
2. **Archivos tocados** (rutas).
3. **Cómo probarlo** (comando exacto y resultado esperado).
4. **Qué quedó pendiente o qué asumí** (si aplica).

Si algo no se pudo hacer, se dice en la **primera línea**. No se entrega a medias sin avisar.

---

## 10. Prohibiciones

- Agregar dependencias sin justificar costo, mantenimiento y alternativa nativa.
- Introducir **Docker, Celery, Redis, React/Vue, una API REST o una SPA**.
- Cambiar el modelo de datos, `negocio_id`, `AUTH_USER_MODEL` o las constraints críticas sin permiso.
- Optimizar antes de medir: primero correcto, después rápido.
- "Limpiar" código que no se entiende: primero preguntar de quién es.
- Tocar archivos fuera de la carpeta del proyecto (`djangollama/ordenapyme`).
- Commits con `.env`, `db.sqlite3`, `static/css/app.css` compilado o capturas con datos reales.

---

## 11. Git

- Ramas: `feat/<tema>`, `fix/<tema>`, `docs/<tema>`.
- Commits en formato Conventional Commits, descripción en español:
  - `feat(ventas): descuenta stock en una sola transacción`
  - `fix(inventario): evita stock negativo con restricción en base`
- Un commit = un cambio coherente. No mezclar migraciones con refactors de plantillas.
- No commitear secretos ni archivos generados.

---

## 12. Checklist antes de decir "terminado"

- [ ] El paso cumple lo que pide `plan.md` y no agrega nada fuera de §1.4.
- [ ] Las reglas RN involucradas están implementadas en el **servicio**, no solo en la interfaz.
- [ ] `python manage.py check` sin errores.
- [ ] `pytest -q` pasa completo.
- [ ] `makemigrations --check --dry-run` no detecta cambios pendientes.
- [ ] Los textos visibles están en español y sin jerga.
- [ ] El filtro por negocio se respeta en toda consulta nueva.
- [ ] No se rompió ninguna regla de §6.

---

## 13. Resumen del producto (para orientarte sin releer todo)

- **OrdenaPyme**: inventario y ventas para retail especializado con **piezas únicas** (juguetes, coleccionables, usados).
- **Piloto**: JuegaConce (Concepción). Un negocio, ~400 productos, 2 usuarios: **dueño** (todo) y **vendedor** (vende y consulta, sin costos).
- **Monolito Django** en capas: Vista → Form → Servicio → ORM.
- Apps: `cuentas`, `inventario`, `ventas`, `tablero`. Catálogo público dentro de `inventario`.
- Lo más delicado: **venta transaccional** (bloqueo + folio + descuento), **pieza única** y **stock nunca negativo**.
- Dinero en **pesos enteros**; zona `America/Santiago`; interfaz en español.
- **El MVP no usa ningún LLM.** El nombre del repositorio es solo una referencia.
- Fuera de alcance: facturación electrónica, pagos en línea, multi-sucursal, app móvil, marketplace, notificaciones por correo.
