# OrdenaPyme — Especificación de desarrollo

> **Versión:** 2.0 · 10/12/2026
> **Propósito:** este documento es la fuente única de verdad para construir el sistema. Está escrito para ser ejecutado por un agente de programación local (Ollama) sin acceso a ningún otro documento del proyecto.
> **Alcance:** aplicación web de inventario y ventas. Un negocio piloto: JuegaConce.

---

## 0. Cómo usar este documento

1. Leerlo **completo** antes de escribir código. No se empieza por el final.
2. Si algo no está especificado aquí, **no se inventa**: se escribe la duda y se detiene esa tarea.
3. Las reglas **RN-xx** son obligatorias y cada una tiene un test asociado (§11).
4. Los nombres de modelos, campos, rutas y servicios están fijados. No se renombran.
5. El orden de construcción está en `AGENTS.md`. Este documento dice **qué**; `AGENTS.md` dice **cómo**.
6. Toda decisión técnica ya tomada está en §18. No se reabre.
7. El alcance de §1 es cerrado: lo que no está ahí, no se construye.
8. Si el código y este documento se contradicen, se corrige el código.

---

## 1. Producto y alcance

### 1.1 Qué es

OrdenaPyme es una aplicación web para que un negocio de retail especializado sepa **qué tiene, qué vendió y qué debe reponer**, sin planillas ni cuadernos.

El problema específico que resuelve: en este rubro conviven dos naturalezas de inventario en la misma bodega.

- **Stock por cantidad:** una caja de LEGO con seis unidades, veinte cartas iguales, diez figuras repetidas.
- **Pieza única:** un Funko determinado, una consola usada, una cámara vintage. Existe una sola y vale una sola.

Los sistemas genéricos asumen cantidad y no distinguen ambos casos. OrdenaPyme los separa en el mismo catálogo, con estado, foto, precio, condición e historial de cada movimiento.

### 1.2 Usuarios

| Rol | Quién | Puede | No puede |
|---|---|---|---|
| `admin` (dueño) | Dueño del negocio | Todo: productos, costos, ventas, anulación, configuración, usuarios | — |
| `vendedor` | Personal de mostrador | Ver inventario, vender, consultar alertas | Ver costos, editar productos, anular ventas, configuración |

Cliente final: no tiene cuenta; solo ve el catálogo público por enlace.

### 1.3 Contexto de operación

- Un negocio por instalación (`negocio_id` en todas las tablas de negocio, aunque el piloto tenga uno).
- Cerca de 400 productos, 2 usuarios, atención en mostrador y por redes sociales.
- Notebook o tablet en el local, teléfono cuando el dueño está fuera.
- Ningún usuario tiene formación técnica: la interfaz se resuelve en pocos clics.

### 1.4 Entra en la versión 1.0

1. Login con email y contraseña, dos roles, bloqueo tras 5 intentos.
2. CRUD de productos con SKU, categoría, proveedor, condición, costo, precio, foto, stock y stock mínimo.
3. Distinción explícita de **pieza única** frente a **stock por cantidad**.
4. Movimientos: entrada, salida (merma/regalo/uso interno) y ajuste por conteo físico.
5. Venta con varios ítems, canal de venta, folio consecutivo y descuento de stock transaccional.
6. Anulación de venta del mismo día, con reposición de stock.
7. Alertas de stock bajo y de productos sin movimiento.
8. Tablero del período: ventas, margen, ticket promedio, top vendidos, rotación y stock muerto.
9. Catálogo público por enlace, sin login, con la marca del negocio.
10. Importación de catálogo desde CSV con validación previa y reporte de rechazos.
11. Datos de demostración (`cargar_demo`) para probar sin cargar el catálogo real.

### 1.5 No entra (lista cerrada)

Facturación electrónica, boletas tributarias, pagos en línea, integración con marketplaces, contabilidad, multi-sucursal, multi-negocio operativo (más de un negocio activo), app móvil nativa, notificaciones push o por correo, analítica predictiva, códigos de barra distintos del QR del catálogo, migración histórica desde la planilla actual.

---

## 2. Glosario

| Término | Significado en este sistema |
|---|---|
| **Negocio** | La tienda. Dueña de todos los datos. |
| **Producto** | Un artículo vendible, con SKU propio. |
| **SKU** | Código único del producto dentro del negocio. Formato sugerido `CAT-0001`. |
| **Pieza única** | Producto del que existe exactamente una unidad. Campo `pieza_unica = true`. |
| **Stock** | Unidades disponibles. Para pieza única vale 0 o 1. |
| **Stock mínimo** | Umbral de reposición. Si `stock <= stock_minimo`, hay alerta. |
| **Condición** | `nuevo`, `usado` o `reacondicionado`. |
| **Movimiento** | Registro inmutable de un cambio de stock: entrada, salida o ajuste. |
| **Venta** | Operación que descuenta stock y genera un folio. |
| **Ítem de venta** | Cada línea de una venta, con precio y costo del momento. |
| **Folio** | Identificador consecutivo de la venta dentro del negocio. Formato `V-000001`. |
| **Canal** | Origen de la venta: `tienda`, `instagram`, `whatsapp`, `otro`. |
| **Stock muerto** | Producto sin ventas en los últimos 60 días. |
| **Auditoría** | Registro de acciones sensibles (anulaciones, cambios de precio, accesos). |

---

## 3. Reglas de negocio

Cada regla indica dónde se implementa y qué test la cubre. Las reglas no se implementan solo en la interfaz: la interfaz es comodidad, la regla vive en el servicio y en la base.

| ID | Regla | Implementación | Test |
|---|---|---|---|
| **RN-01** | Un producto es `pieza_unica` o stock por cantidad. Si es pieza única, su stock nunca supera 1. | `Producto.clean()` + `CheckConstraint` + servicios | T-04 |
| **RN-02** | Ninguna operación puede dejar stock negativo. | Servicio con bloqueo + `CheckConstraint(stock >= 0)` | T-06 |
| **RN-03** | Toda venta descuenta stock y crea sus movimientos en **una sola transacción**. Si falla un ítem, no se guarda nada. | `ventas.servicios.registrar_venta()` con `transaction.atomic()` | T-08 |
| **RN-04** | El folio es consecutivo por negocio y no se reutiliza nunca. | `siguiente_folio()` con bloqueo del negocio + `unique_together` + reintento | T-10 |
| **RN-05** | Solo se anula una venta del mismo día. Al anular, se repone el stock y la venta queda marcada, no se borra. | `anular_venta()` | T-12, T-13 |
| **RN-06** | Los movimientos son inmutables: se crean, no se editan ni se borran. | `Movimiento.save()` bloquea `update`; admin en solo lectura | T-14 |
| **RN-07** | Toda consulta de datos de negocio se filtra por `negocio_id` (salvo `VentaItem`, que hereda por la venta, y `Auditoria`, que hereda por el usuario). | Manager `ParaNegocio` + middleware `request.negocio` | T-16 |
| **RN-08** | El vendedor no ve costos, márgenes ni configuración. | Mixin `SoloAdminMixin` + plantillas sin esos campos | T-03 |
| **RN-09** | Un producto inactivo no se vende ni aparece en el catálogo público. | Servicio de venta + query del catálogo | T-15 |
| **RN-10** | Hay alerta de stock bajo cuando `stock <= stock_minimo`, `stock_minimo > 0`, el producto está activo y **no** es pieza única. | `tablero.servicios.alertas_stock_bajo()` | T-17 |
| **RN-11** | El stock muerto es un producto sin ventas en 60 días. | `tablero.servicios.stock_muerto()` | T-18 |
| **RN-12** | El catálogo público no expone costo, stock exacto ni datos internos: solo nombre, foto, precio, condición y disponibilidad. | Vista pública + plantilla | T-15 |
| **RN-13** | El dinero se maneja en pesos enteros: total = Σ (precio_unitario × cantidad); margen = precio de venta − costo. | Campos `PositiveIntegerField` + servicio | T-07 |
| **RN-14** | La importación CSV valida todo el archivo antes de escribir. Con un solo error, no se guarda ninguna fila. | `importar_catalogo` | T-19 |
| **RN-15** | La sesión expira a los 30 minutos de inactividad. | `SESSION_COOKIE_AGE` + `SESSION_SAVE_EVERY_REQUEST` | T-22 |
| **RN-16** | Cinco intentos fallidos bloquean la cuenta 15 minutos, con mensaje genérico. | `django-axes` | T-23 |
| **RN-17** | Cada ítem de venta guarda el costo del momento: el margen histórico no cambia si el costo sube después. | Campo `VentaItem.costo_unitario` copiado al crear | T-20 |
| **RN-18** | No hay operaciones anónimas: todo movimiento y toda venta tienen usuario. | FK `usuario` obligatoria (`PROTECT`) | T-21 |

---

## 4. Modelo de datos

### 4.1 Relaciones

```
Negocio 1─┬─< Usuario
          ├─< Categoria ──< Producto
          ├─< Proveedor ──< Producto
          ├─< Producto ──< Movimiento
          └─< Venta ──< VentaItem >── Producto
Usuario 1─< Venta
Usuario 1─< Movimiento
Usuario 1─< Auditoria
```

Ocho tablas de negocio más `auditoria`. Los históricos nunca se borran: `producto.activo = false`, `venta.estado = "anulada"`.

Notas de implementación:

- `Auditoria` **no** lleva `negocio_id`: se llega al negocio a través de `usuario`. Es la segunda excepción a RN-07, junto con `VentaItem`.
- Los nombres de los títulos son lógicos. **No se define `db_table`**: Django crea `cuentas_negocio`, `inventario_producto`, `ventas_venta`, etc. El agente no debe inventar nombres de tabla.

### 4.2 Tabla `negocio` — modelo `Negocio`

| Campo | Tipo | Nulo | Default | Notas |
|---|---|---|---|---|
| `nombre` | `CharField(120)` | No | — | Nombre comercial |
| `rut` | `CharField(20)` | Sí | `""` | Opcional |
| `logo` | `ImageField(upload_to="negocios/")` | Sí | — | PNG/JPG ≤ 2 MB |
| `color` | `CharField(7)` | No | `"#0E2841"` | Color de marca del catálogo |
| `moneda` | `CharField(3)` | No | `"CLP"` | Fijo en el MVP |
| `token` | `SlugField(max_length=40, unique=True)` | No | — | Identificador del catálogo público (`/catalogo/<token>/`). Minúsculas, sin espacios |
| `creado_en` | `DateTimeField(auto_now_add=True)` | No | — | |

`clean()`: normaliza `token` a minúsculas y reemplaza espacios por `-`. Si el token choca con otro negocio, `ValidationError("Ese enlace de catálogo ya está en uso.")`. `ordering = ["nombre"]`.

### 4.3 Tabla `usuario` — modelo `Usuario`

Autenticación por **email**, no por username.

| Campo | Tipo | Nulo | Default | Notas |
|---|---|---|---|---|
| `negocio` | `FK(Negocio, on_delete=PROTECT, related_name="usuarios")` | Sí | — | NULL **solo** para superusuario de arranque; obligatorio para el resto (validado en `clean()`) |
| `nombre` | `CharField(120)` | No | — | Nombre de la persona |
| `email` | `EmailField(unique=True)` | No | — | `USERNAME_FIELD`, se guarda en minúsculas |
| `password` | (heredado de `AbstractBaseUser`) | No | — | Hash gestionado por Django |
| `rol` | `CharField(20, choices=ROL_CHOICES)` | No | `"vendedor"` | `admin` / `vendedor` |
| `activo` | `BooleanField(default=True)` | No | `True` | Login bloqueado si es `False` |
| `ultimo_acceso` | `DateTimeField(null=True, blank=True)` | Sí | — | Se actualiza al iniciar sesión |
| `creado_en` | `DateTimeField(auto_now_add=True)` | No | — | |

Hereda de `AbstractBaseUser` y `PermissionsMixin`. `USERNAME_FIELD = "email"`, `REQUIRED_FIELDS = ["nombre"]`. Propiedad `es_admin` → `rol == "admin" or is_superuser`.

**Ojo:** `PermissionsMixin` aporta `is_superuser`, `groups` y `user_permissions`, pero **no** aporta `is_staff`. Se declara explícitamente:

```python
is_staff = models.BooleanField(default=False)
```

Sin ese campo, el admin de Django rechaza el acceso.

`clean()`: si `not self.is_superuser` y `negocio_id is None` → `ValidationError("Todo usuario debe pertenecer a un negocio.")`. El único usuario sin negocio es el superusuario de arranque.

Campos heredados obligatorios: `last_login` no se usa (se usa `ultimo_acceso`), `is_active` se reemplaza funcionalmente por `activo` (mantener `is_active` sincronizado en `save()`).

**Manager:** `objects = UsuarioManager()` (subclase de `BaseUserManager`) con:

```python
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
```

El superusuario de arranque queda con `negocio=None`; el resto de usuarios siempre tiene negocio.

### 4.4 Tabla `categoria` — modelo `Categoria`

| Campo | Tipo | Nulo | Default |
|---|---|---|---|
| `negocio` | `FK(Negocio, PROTECT, related_name="categorias")` | No | — |
| `nombre` | `CharField(80)` | No | — |

`unique_together = (("negocio", "nombre"),)`. `ordering = ["nombre"]`.

### 4.5 Tabla `proveedor` — modelo `Proveedor`

| Campo | Tipo | Nulo | Default |
|---|---|---|---|
| `negocio` | `FK(Negocio, PROTECT, related_name="proveedores")` | No | — |
| `nombre` | `CharField(120)` | No | — |
| `contacto` | `CharField(120)` | Sí | `""` |
| `telefono` | `CharField(30)` | Sí | `""` |
| `email` | `EmailField()` | Sí | `""` |
| `notas` | `TextField()` | Sí | `""` |

`ordering = ["nombre"]`.

### 4.6 Tabla `producto` — modelo `Producto`

| Campo | Tipo | Nulo | Default | Notas |
|---|---|---|---|---|
| `negocio` | `FK(Negocio, PROTECT, related_name="productos")` | No | — | |
| `sku` | `CharField(40)` | No | — | Único por negocio |
| `nombre` | `CharField(160)` | No | — | |
| `descripcion` | `TextField(blank=True)` | Sí | `""` | |
| `categoria` | `FK(Categoria, SET_NULL, null=True)` | Sí | — | |
| `proveedor` | `FK(Proveedor, SET_NULL, null=True)` | Sí | — | |
| `condicion` | `CharField(15, choices=CONDICION_CHOICES)` | No | `"nuevo"` | `nuevo` / `usado` / `reacondicionado` |
| `precio_venta` | `PositiveIntegerField()` | No | — | Pesos enteros |
| `costo` | `PositiveIntegerField(default=0)` | No | `0` | Pesos enteros |
| `stock` | `PositiveIntegerField(default=0)` | No | `0` | |
| `stock_minimo` | `PositiveIntegerField(default=0)` | No | `0` | |
| `pieza_unica` | `BooleanField(default=False)` | No | `False` | |
| `publicado` | `BooleanField(default=False)` | No | `False` | Aparece en catálogo público |
| `foto` | `ImageField(upload_to="productos/%Y/%m/")` | Sí | — | ≤ 5 MB |
| `activo` | `BooleanField(default=True)` | No | `True` | Borrado lógico |
| `ultimo_movimiento` | `DateTimeField(null=True, blank=True)` | Sí | — | Se actualiza en cada movimiento |
| `creado_en` | `DateTimeField(auto_now_add=True)` | No | — | |
| `actualizado_en` | `DateTimeField(auto_now=True)` | No | — | |

**Restricciones (`Meta.constraints`):**

```python
CheckConstraint(condition=Q(stock__gte=0), name="producto_stock_no_negativo")
CheckConstraint(condition=Q(precio_venta__gte=0), name="producto_precio_no_negativo")
CheckConstraint(condition=Q(costo__gte=0), name="producto_costo_no_negativo")
CheckConstraint(
    condition=Q(pieza_unica=False) | Q(stock__lte=1),
    name="producto_pieza_unica_stock_maximo_uno",
)
```

**Otros:** `unique_together = (("negocio", "sku"),)`; `ordering = ["nombre"]`; índices en `("negocio", "activo")` y `("negocio", "categoria")`.

**Propiedades:** `disponible` → `stock > 0`; `margen` → `precio_venta - costo`; `etiqueta_stock` → `"Pieza única"` si `pieza_unica`, si no `"Stock"`.

**Reglas de `clean()`:** si `pieza_unica` y `stock > 1` → `ValidationError` ("Una pieza única no puede tener más de una unidad"); si `pieza_unica` y `stock_minimo > 0` → forzar `stock_minimo = 0`.

### 4.7 Tabla `movimiento` — modelo `Movimiento`

| Campo | Tipo | Nulo | Default | Notas |
|---|---|---|---|---|
| `negocio` | `FK(Negocio, PROTECT, related_name="movimientos")` | No | — | |
| `producto` | `FK(Producto, PROTECT, related_name="movimientos")` | No | — | |
| `tipo` | `CharField(10, choices=TIPO_MOVIMIENTO_CHOICES)` | No | — | `entrada` / `salida` / `ajuste` |
| `cantidad` | `PositiveIntegerField()` | No | — | Siempre > 0 |
| `costo_unitario` | `PositiveIntegerField(null=True)` | Sí | — | Solo en entradas |
| `motivo` | `CharField(160)` | No | — | Obligatorio en todos los tipos |
| `referencia` | `CharField(80, blank=True)` | Sí | `""` | Folio de venta, o `"anterior->nuevo"` en ajustes |
| `usuario` | `FK(Usuario, PROTECT, related_name="movimientos")` | No | — | |
| `creado_en` | `DateTimeField(auto_now_add=True)` | No | — | |

**Restricciones:** `CheckConstraint(condition=Q(cantidad__gt=0), name="movimiento_cantidad_positiva")`. Índice `("producto", "-creado_en")`.

**Semántica de `ajuste`:** `cantidad = abs(stock_nuevo - stock_anterior)` y `referencia = f"{stock_anterior}->{stock_nuevo}"`. El motivo explica la causa del conteo.

**Inmutabilidad:** `save()` lanza `ValueError` si `self.pk` ya existe y el registro existe en base. No se implementa `delete()`; en el admin el modelo es de solo lectura.

### 4.8 Tabla `venta` — modelo `Venta`

| Campo | Tipo | Nulo | Default | Notas |
|---|---|---|---|---|
| `negocio` | `FK(Negocio, PROTECT, related_name="ventas")` | No | — | |
| `folio` | `CharField(20)` | No | — | Formato `V-000001` |
| `fecha` | `DateTimeField(auto_now_add=True)` | No | — | |
| `canal` | `CharField(15, choices=CANAL_CHOICES)` | No | — | `tienda` / `instagram` / `whatsapp` / `otro` |
| `total` | `PositiveIntegerField(default=0)` | No | `0` | Pesos enteros |
| `estado` | `CharField(12, choices=ESTADO_CHOICES)` | No | `"confirmada"` | `confirmada` / `anulada` |
| `usuario` | `FK(Usuario, PROTECT, related_name="ventas")` | No | — | Quien vende |

**Restricciones:** `unique_together = (("negocio", "folio"),)`. `ordering = ["-fecha"]`.

**Borrado:** una venta no se borra nunca; solo cambia a `estado="anulada"` (§8.2). El admin la muestra en solo lectura.

**Propiedad `anulable`:** `estado == "confirmada" and timezone.localtime(self.fecha).date() == timezone.localdate()`. Se usa `localtime()` porque `fecha` se guarda en UTC: comparar `fecha.date()` directamente fallaría cerca de medianoche en Santiago.

### 4.9 Modelo `VentaItem` (tabla `ventas_ventaitem`)

| Campo | Tipo | Nulo | Default | Notas |
|---|---|---|---|---|
| `venta` | `FK(Venta, CASCADE, related_name="items")` | No | — | |
| `producto` | `FK(Producto, PROTECT, related_name="venta_items")` | No | — | |
| `cantidad` | `PositiveIntegerField()` | No | — | > 0 |
| `precio_unitario` | `PositiveIntegerField()` | No | — | Copiado del producto al vender |
| `costo_unitario` | `PositiveIntegerField(default=0)` | No | `0` | Copiado del producto al vender |

**Restricciones:** `CheckConstraint(condition=Q(cantidad__gt=0), name="ventaitem_cantidad_positiva")`.

**Nota:** esta tabla **no** lleva `negocio_id`; hereda el negocio a través de `venta`. Es una de las dos excepciones a RN-07, junto con `Auditoria`.

### 4.10 Tabla `auditoria` — modelo `Auditoria`

| Campo | Tipo | Nulo | Notas |
|---|---|---|---|
| `usuario` | `FK(Usuario, SET_NULL, null=True)` | Sí | |
| `accion` | `CharField(40)` | No | `anular_venta`, `importar_catalogo` |
| `entidad` | `CharField(40)` | No | `venta`, `producto`, `usuario` |
| `entidad_id` | `BigIntegerField(null=True)` | Sí | |
| `datos` | `JSONField(null=True, blank=True)` | Sí | Contexto del cambio |
| `ip` | `GenericIPAddressField(null=True)` | Sí | |
| `creado_en` | `DateTimeField(auto_now_add=True)` | No | |

Solo lectura. Se escribe desde los servicios, nunca desde las vistas.

### 4.11 Migraciones: reglas

1. `AUTH_USER_MODEL = "cuentas.Usuario"` **antes** de la primera migración.
2. Una migración inicial por app (`cuentas`, `inventario`, `ventas`), no una sola gigante.
3. Las migraciones ya aplicadas no se editan ni se borran.
4. Tras crear los modelos: `python manage.py makemigrations` y revisar que el SQL incluya las constraints (`python manage.py sqlmigrate inventario 0001`).

### 4.12 Choices exactos (copiar tal cual)

```python
# cuentas/models.py
ROL_CHOICES = [("admin", "Administrador"), ("vendedor", "Vendedor")]

# inventario/models.py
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

# ventas/models.py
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
```

Los valores de la base son los de la izquierda (en minúsculas); las etiquetas visibles, los de la derecha. No se traducen ni se agregan valores fuera de esta lista.

---

## 5. Arquitectura y estructura

### 5.1 Capas

```
Vista → Form/FormSet → Servicio de dominio → ORM
```

- La **vista** recibe, valida permisos, arma contexto y elige plantilla. No calcula stock ni totales.
- El **formulario** valida entrada y muestra errores junto al campo.
- El **servicio** ejecuta reglas de negocio dentro de `transaction.atomic()`.
- El **modelo** solo describe datos y constraints.

`SoloAdminMixin` (`cuentas/mixins.py`): si `request.user.es_admin` es falso, lanza `PermissionDenied` → 403 con el mensaje de §6. No redirige.

### 5.2 Apps

| App | Contiene |
|---|---|
| `cuentas` | `Negocio`, `Usuario`, manager `ParaNegocio`, middleware, login, configuración |
| `inventario` | `Categoria`, `Proveedor`, `Producto`, `Movimiento`, servicios de stock, catálogo público, importador |
| `ventas` | `Venta`, `VentaItem`, `Auditoria`, servicios de venta, historial |
| `tablero` | Vistas de tablero y alertas, consultas agregadas |

El admin de Django registra todos los modelos. `Movimiento`, `Venta`, `VentaItem` y `Auditoria` se registran en **solo lectura** (sin agregar, cambiar ni borrar). El admin es la vía para crear el primer `Negocio` y los usuarios iniciales. Las ventas no se borran: se anulan.

### 5.3 Estructura de archivos

```
ordenapyme/
├── manage.py
├── requirements.txt
├── pytest.ini
├── .env.example
├── .gitignore
├── config/
│   ├── settings/{base,dev,prod}.py
│   ├── urls.py
│   └── wsgi.py
├── cuentas/
│   ├── models.py  managers.py  middleware.py  forms.py  views.py  urls.py
│   ├── mixins.py  decorators.py
│   └── templatetags/formato.py
├── inventario/
│   ├── models.py  forms.py  servicios.py  excepciones.py
│   ├── views.py  views_publicas.py  urls.py
│   └── management/commands/{importar_catalogo,cargar_demo}.py
├── ventas/
│   ├── models.py  forms.py  servicios.py  excepciones.py  views.py  urls.py
├── tablero/
│   ├── servicios.py  views.py  urls.py
├── templates/
│   ├── base.html
│   ├── partials/{_tabla,_alerta,_badge_estado,_campo,_paginacion,_mensajes}.html
│   ├── cuentas/  inventario/  ventas/  tablero/  catalogo/
├── static/{css/input.css, js/app.js, js/alpine.min.js}
├── datos/ejemplo.csv
├── deploy/{nginx.conf, ordenapyme.service, despliegue.md}
└── docs/erd.md
```

### 5.4 Multi-negocio

`cuentas/managers.py`:

```python
class ParaNegocioQuerySet(models.QuerySet):
    def del_negocio(self, negocio):
        return self.filter(negocio=negocio)

class ParaNegocioManager(models.Manager.from_queryset(ParaNegocioQuerySet)):
    pass
```

`middleware.py`: expone `request.negocio` (el del usuario autenticado, o `None`). Los modelos `Producto`, `Movimiento`, `Venta`, `Categoria`, `Proveedor` usan `objects = ParaNegocioManager()`. `VentaItem` y `Auditoria` usan el manager por defecto.

`NegocioMiddleware` se agrega en `MIDDLEWARE` **después** de `django.contrib.auth.middleware.AuthenticationMiddleware`. Si el usuario no está autenticado, `request.negocio = None`; no lanza error. El superusuario de arranque (`negocio=None`) se usa solo para `/admin/`; para operar el sistema se crea un usuario `admin` con negocio.

---

## 6. Rutas y permisos

| Nombre | URL | Vista | Plantilla | Rol | Método |
|---|---|---|---|---|---|
| `login` | `/cuentas/login/` | `LoginView` | `cuentas/login.html` | anónimo | GET/POST |
| `logout` | `/cuentas/logout/` | `LogoutView` | — | autenticado | POST |
| `tablero` | `/` | `tablero.views.inicio` | `tablero/inicio.html` | ambos | GET |
| `producto_lista` | `/productos/` | `inventario.views.lista` | `inventario/lista.html` | ambos | GET |
| `producto_crear` | `/productos/nuevo/` | `inventario.views.crear` | `inventario/form.html` | admin | GET/POST |
| `producto_detalle` | `/productos/<int:pk>/` | `inventario.views.detalle` | `inventario/detalle.html` | ambos | GET |
| `producto_editar` | `/productos/<int:pk>/editar/` | `inventario.views.editar` | `inventario/form.html` | admin | GET/POST |
| `producto_publicar` | `/productos/<int:pk>/publicar/` | `inventario.views.publicar` | — | admin | POST |
| `producto_estado` | `/productos/<int:pk>/estado/` | `inventario.views.cambiar_estado` | — | admin | POST |
| `movimiento_entrada` | `/productos/<int:pk>/entrada/` | `inventario.views.entrada` | `inventario/movimiento_form.html` | admin | GET/POST |
| `movimiento_salida` | `/productos/<int:pk>/salida/` | `inventario.views.salida` | `inventario/movimiento_form.html` | admin | GET/POST |
| `movimiento_ajuste` | `/productos/<int:pk>/ajuste/` | `inventario.views.ajuste` | `inventario/movimiento_form.html` | admin | GET/POST |
| `movimiento_lista` | `/movimientos/` | `inventario.views.movimientos` | `inventario/movimientos.html` | ambos | GET |
| `venta_nueva` | `/ventas/nueva/` | `ventas.views.nueva` | `ventas/nueva.html` | ambos | GET/POST |
| `venta_lista` | `/ventas/` | `ventas.views.lista` | `ventas/lista.html` | ambos | GET |
| `venta_detalle` | `/ventas/<int:pk>/` | `ventas.views.detalle` | `ventas/detalle.html` | ambos | GET |
| `venta_anular` | `/ventas/<int:pk>/anular/` | `ventas.views.anular` | — | admin | POST |
| `alertas` | `/alertas/` | `tablero.views.alertas` | `tablero/alertas.html` | ambos | GET |
| `catalogo` | `/catalogo/<slug:token>/` | `inventario.views_publicas.catalogo` | `catalogo/lista.html` | anónimo | GET |
| `configuracion` | `/configuracion/` | `cuentas.views.configuracion` | `cuentas/configuracion.html` | admin | GET/POST |
| `admin` | `/admin/` | Admin Django | — | admin | — |

Reglas:

1. Todo lo que no sea `login`, `logout` ni `catalogo` exige autenticación.
2. Los `POST` piden CSRF; nunca se aceptan cambios por `GET`.
3. Las vistas de escritura verifican que el objeto pertenezca a `request.negocio` (404 si no).
4. Los listados paginan de a 25.
5. Si un `vendedor` entra a una vista o URL de `admin`, se responde **403** con el mensaje "No tienes permiso para esta acción." No se redirige en silencio ni se muestra la pantalla vacía.
6. Las acciones `producto_publicar`, `producto_estado` y `venta_anular` solo aceptan **POST**; un GET responde 405.

---

## 7. Pantallas

Convención general: una acción principal por pantalla, siempre en la misma posición; mensajes de error junto al campo; textos en español, sin jerga.

### 7.1 Login (`/cuentas/login/`)

- Campos: **Email**, **Contraseña**. Botón "Entrar".
- Formulario: `cuentas.forms.LoginForm(AuthenticationForm)` con `username = forms.EmailField(label="Email")` y `password = forms.CharField(label="Contraseña", widget=forms.PasswordInput)`. La vista es `LoginView` con `template_name="cuentas/login.html"` y `authentication_form=LoginForm`.
- Validaciones: email con formato; contraseña no vacía.
- Error (siempre genérico): "Email o contraseña incorrectos."
- Bloqueo (RN-16): "Demasiados intentos. Intenta nuevamente en 15 minutos."
- Al entrar: redirige a `/` y actualiza `ultimo_acceso` (señal `user_logged_in` en `cuentas/signals.py`, registrada en `CuentasConfig.ready()`).
- Sin registro público: los usuarios los crea el admin.

### 7.2 Tablero (`/`)

- Selector de período: este mes (default), mes anterior, últimos 30 días, rango libre.
- Tarjetas: **Ventas del período** (monto), **N° de ventas**, **Margen bruto**, **Ticket promedio**, **Alertas abiertas** (contador, enlaza a `/alertas/`).
- Tabla "Top 10 vendidos": producto, unidades, monto.
- Tabla "Rotación por categoría": categoría, unidades vendidas, % del total.
- Aviso de stock muerto: cantidad de productos sin venta en 60 días y capital inmovilizado (`Σ (costo × stock)`), con enlace a alertas.
- Estado vacío: "Aún no hay ventas en este período."
- El vendedor ve la misma pantalla **sin** margen ni capital inmovilizado.

### 7.3 Productos (`/productos/`)

- Buscador por nombre o SKU (texto libre, `icontains`).
- Filtros: categoría, condición, estado (`activo`/`inactivo`), disponibilidad (`con stock`/`sin stock`), tipo (`pieza única`/`stock`).
- **Categorías y proveedores** se crean y editan desde el **admin de Django**; en el MVP no tienen pantalla propia. El formulario de producto solo muestra los del negocio de la sesión.
- Tabla: SKU, nombre, tipo (badge), condición (badge), stock, precio, estado. 25 por página.
- Orden por nombre ascendente; se puede alternar por stock.
- Acciones por fila: ver ficha; (admin) editar, entrada, ajuste, activar/desactivar.
- Estado vacío: "No hay productos que coincidan con la búsqueda." + botón "Crear producto" (admin).
- El vendedor no ve la columna de costo ni el margen.

### 7.4 Ficha de producto (`/productos/<pk>/`)

- Cabecera: foto, nombre, SKU, tipo, condición, categoría, proveedor.
- Datos: stock actual, stock mínimo, precio, (admin) costo y margen unitario, última venta, último movimiento.
- Acciones (admin): Editar, Registrar entrada, Registrar salida, Ajustar stock, Publicar/despublicar, Activar/desactivar.
- Tabla "Últimos 20 movimientos": fecha, tipo, cantidad, motivo, usuario, referencia.
- Aviso si es pieza única: "Pieza única: solo puede venderse una unidad."

### 7.5 Movimiento (`/productos/<pk>/entrada|salida|ajuste/`)

| Tipo | Campos | Reglas |
|---|---|---|
| Entrada | Cantidad, costo unitario, motivo | Suma stock; costo actualiza `producto.costo` si se informa |
| Salida | Cantidad, motivo (obligatorio: merma, regalo, uso interno) | No puede superar el stock; pieza única solo 1 |
| Ajuste | Stock nuevo (conteo físico), motivo | Registra diferencia y `referencia="anterior→nuevo"` |

- Confirmación: "Stock actualizado: 12 → 15."
- Error: "No puedes sacar 5 unidades: hay 3 disponibles."

### 7.6 Ventas (`/ventas/`)

- Filtros: rango de fechas, canal, estado.
- Tabla: folio, fecha, canal, ítems, total, estado. 25 por página.
- Total del período visible arriba.
- Estado vacío: "No hay ventas en el período seleccionado."

### 7.7 Nueva venta (`/ventas/nueva/`)

- Paso 1: buscador de productos por nombre o SKU (resultados en vivo con Alpine.js, máximo 10), muestra nombre, tipo, stock y precio.
  - **Cómo funciona el "en vivo" sin crear una API**: la vista arma `productos_json` como **lista de diccionarios** (no como texto) con `id`, `sku`, `nombre`, `precio_venta`, `stock` y `pieza_unica` de los productos activos del negocio. La plantilla la serializa con `{{ productos_json|json_script:"productos-disponibles" }}`; Alpine lee ese `<script>` y filtra en memoria. No se crea endpoint, vista JSON ni DRF.
  - Con ~400 productos el JSON pesa pocos cientos de KB; es aceptable. Si el catálogo superara los 2.000 productos, se detiene el trabajo y se pregunta antes de cambiar el enfoque.
- Paso 2: carrito con producto, cantidad, precio unitario, subtotal. Se puede quitar una línea. Pieza única: cantidad fija en 1.
- Paso 3: canal de venta (obligatorio) y total en grande.
- Botón "Confirmar venta" (una sola acción). Deshabilitado con carrito vacío.
- Éxito: redirige al detalle con mensaje "Venta V-000123 registrada."
- Errores: "No hay stock suficiente de «Funko Pop Spider-Man» (disponible: 1)." / "El producto está inactivo."

### 7.8 Detalle de venta (`/ventas/<pk>/`)

- Cabecera: folio, fecha, canal, vendedor, estado (badge).
- Tabla de ítems: producto, cantidad, precio unitario, costo unitario (solo admin), subtotal.
- Total.
- Acción (admin, si `anulable`): "Anular venta", con confirmación explícita.
- Si ya está anulada, banda "Venta anulada" y sin acciones.

### 7.9 Alertas (`/alertas/`)

- Dos secciones: **Stock bajo** y **Sin movimiento (60 días)**.
- Stock bajo: producto, stock, mínimo, sugerido a reponer (`stock_minimo - stock`, mínimo 1), enlace a entrada.
- Sin movimiento: producto, días sin venta, capital inmovilizado (`costo × stock`), enlace a ficha.
- Estado vacío por sección: "Sin alertas de stock bajo." / "Todos los productos se han movido en los últimos 60 días."

### 7.10 Catálogo público (`/catalogo/<token>/`)

- Sin login. Un `token` por negocio (`slug` fijo, por ejemplo `juegaconce`).
- Encabezado con nombre, logo y color del negocio.
- Grilla responsive de productos: foto, nombre, precio, condición, disponibilidad ("Disponible" / "Agotado").
- Solo productos `activo=True`, `publicado=True`. Nunca muestra costo, stock exacto ni stock mínimo.
- Filtro por categoría y condición. Búsqueda por nombre.
- Sin carrito ni precios de oferta.

### 7.11 Configuración (`/configuracion/`)

- Nombre, RUT, logo, color y token del catálogo. Solo admin.
- Lista de usuarios del negocio y botón "Crear vendedor".
- Una sola URL y una sola vista: los dos formularios se distinguen con un campo oculto `accion` (`guardar_negocio` o `crear_vendedor`). **No se crean rutas nuevas.**
- Al crear un vendedor: email único, nombre obligatorio y contraseña temporal de al menos 10 caracteres; el vendedor recibe `rol="vendedor"` y el `negocio` de la sesión.
- Validaciones: token único y en minúsculas; logo PNG/JPG ≤ 2 MB; color en formato `#RRGGBB`.

---

## 8. Servicios de dominio

Firmas fijas. Todos reciben `negocio` explícito y `usuario` cuando corresponde. Todos lanzan excepciones propias definidas en `inventario/excepciones.py` y `ventas/excepciones.py`.

### 8.1 `inventario/servicios.py`

```python
def registrar_entrada(*, negocio, producto, cantidad, costo_unitario, motivo, usuario) -> Movimiento
```
- Valida `cantidad > 0` y `motivo` no vacío; verifica `producto.negocio_id == negocio.id`.
- Bloquea el producto, suma stock, actualiza `ultimo_movimiento`, crea `Movimiento(tipo="entrada")` con `costo_unitario`.
- Si `costo_unitario` viene informado, actualiza `producto.costo`.
- **Pieza única:** si ya tiene `stock = 1`, no se puede ingresar otra unidad; lanza `ErrorDeNegocio("Esta pieza única ya está en stock.")`. En otro caso, `cantidad` debe ser 1.

```python
def registrar_salida(*, negocio, producto, cantidad, motivo, usuario) -> Movimiento
```
- Misma validación. Si `pieza_unica` y `cantidad != 1` → `PiezaUnicaError`.
- Si `cantidad > producto.stock` → `StockInsuficiente` con el disponible.
- Descuenta stock y crea `Movimiento(tipo="salida")`.

```python
def ajustar_stock(*, negocio, producto, stock_nuevo, motivo, usuario) -> Movimiento | None
```
- `stock_nuevo >= 0`; si `pieza_unica`, solo 0 o 1.
- Si `stock_nuevo == producto.stock`, **no crea movimiento** y devuelve `None`; la vista muestra "El stock no cambió." (crear un movimiento de cantidad 0 violaría `cantidad > 0`).
- Crea `Movimiento(tipo="ajuste", cantidad=abs(diferencia), referencia=f"{anterior}->{nuevo}")`.
- Fija `producto.stock = stock_nuevo`.

### 8.2 `ventas/servicios.py`

```python
def siguiente_folio(negocio) -> str
```
- Bloquea la fila del negocio (`Negocio.objects.select_for_update().get(pk=negocio.pk)`). El bloqueo debe estar dentro de la transacción de `registrar_venta()`.
- Busca la última venta **por `id`** (no por `folio`, para evitar comparar texto): `Venta.objects.filter(negocio=negocio).order_by("-id").first()`.
- Extrae el número de su folio (`int(folio.split("-")[1])`) y suma 1; si no hay ventas, empieza en 1.
- Devuelve `f"V-{correlativo:06d}"`. Con más de 999.999 ventas, el formato sigue funcionando (7 dígitos) y el `unique` protege igual.

```python
def registrar_venta(*, negocio, usuario, canal, items) -> Venta
```
- `items`: lista de dicts `{"producto_id": int, "cantidad": int}`. Se agrupan por producto.
- Validaciones previas: carrito no vacío, `canal` válido, cantidades > 0.
- Dentro de `transaction.atomic()`: bloquea cada producto en orden de `pk` (evita interbloqueos), valida stock y estado, calcula subtotales, crea `Venta` + `VentaItem`, descuenta stock, crea un `Movimiento(tipo="salida", referencia=folio, motivo="Venta <folio>")` por producto, actualiza `ultimo_movimiento`, fija `total`.
- Si cualquier ítem falla, se aborta todo: `StockInsuficiente`, `PiezaUnicaError`, `ProductoInactivoError`.
- Si el folio colisiona (`IntegrityError`), reintenta hasta 3 veces generando uno nuevo.

```python
def anular_venta(*, venta, usuario) -> Venta
```
- Solo si `venta.anulable` (confirmada y del mismo día); si no, `VentaNoAnulable`.
- Dentro de `transaction.atomic()`: repone stock de cada ítem, crea `Movimiento(tipo="entrada", motivo="Anulación <folio>", referencia=folio)`, marca `estado="anulada"` y registra `Auditoria(accion="anular_venta")`.
- **Caso especial de pieza única:** si el producto ya volvió a stock 1 (se reingresó a mano después de la venta), no se suma otra unidad; se deja en 1, no se crea movimiento de reposición y se deja constancia en `Auditoria.datos`. Esto evita violar `pieza_unica ⇒ stock <= 1`.
- No borra nada y no devuelve el folio a la numeración.

### 8.3 `tablero/servicios.py`

```python
def resumen_periodo(negocio, desde, hasta) -> dict
def top_vendidos(negocio, desde, hasta, limite=10) -> list[dict]
def rotacion_por_categoria(negocio, desde, hasta) -> list[dict]
def alertas_stock_bajo(negocio) -> QuerySet[Producto]
def stock_muerto(negocio, dias=60) -> QuerySet[Producto]
```
- `resumen_periodo` devuelve: `ventas_monto`, `ventas_cantidad`, `margen`, `ticket_promedio`, `alertas_abiertas`. Solo cuenta ventas `estado="confirmada"`.
- `margen` = `Σ (precio_unitario - costo_unitario) × cantidad`, calculado sobre `VentaItem`.
- `alertas_stock_bajo`: `activo=True`, `pieza_unica=False`, `stock <= stock_minimo` y `stock_minimo > 0`.
- `stock_muerto`: productos activos, con `stock > 0`, sin ítems de venta confirmada en los últimos `dias`. El capital inmovilizado de cada uno es `costo × stock`.

### 8.4 Excepciones

```python
class ErrorDeNegocio(Exception): ...
class StockInsuficiente(ErrorDeNegocio): ...      # producto, disponible, pedido
class PiezaUnicaError(ErrorDeNegocio): ...
class ProductoInactivoError(ErrorDeNegocio): ...
class VentaNoAnulable(ErrorDeNegocio): ...
class CarritoVacio(ErrorDeNegocio): ...
class ArchivoInvalido(ErrorDeNegocio): ...        # importador
```

Cada excepción lleva un mensaje en español listo para mostrar al usuario.

---

## 9. Importador CSV

Comando:

```bash
python manage.py importar_catalogo --archivo datos/ejemplo.csv --negocio 1 --dry-run
```

**Formato del archivo:** UTF-8 (se acepta BOM), separador coma, primera fila de encabezados.

**Lectura:** `pandas.read_csv(ruta, dtype=str, keep_default_na=False, encoding="utf-8-sig")`. Todo se lee como texto y se convierte/valida fila por fila; un valor inválido es un error de esa fila, no una excepción del archivo completo.

**Columnas del archivo, en este orden:**

| Columna | Tipo | Regla |
|---|---|---|
| `sku` | texto | Único en el negocio; no vacío; ≤ 40 caracteres |
| `nombre` | texto | Obligatorio; ≤ 160 |
| `categoria` | texto | Se crea si no existe |
| `proveedor` | texto | Se crea si no existe; puede ir vacío |
| `condicion` | texto | `nuevo`/`usado`/`reacondicionado`; default `nuevo` |
| `precio_venta` | entero | Obligatorio; ≥ 0; sin puntos ni símbolos |
| `costo` | entero | Default 0 |
| `stock` | entero | Default 0; si es pieza única, 0 o 1 |
| `stock_minimo` | entero | Default 0 |
| `pieza_unica` | booleano | `si`/`no`, `true`/`false`, `1`/`0`; default `no` |
| `publicado` | booleano | Default `no` |
| `descripcion` | texto | Opcional |

**Comportamiento:**

1. Valida encabezados exactos; si falta uno, aborta sin escribir.
2. Valida todas las filas y acumula errores `(linea, motivo, contenido)`.
3. Si hay cualquier error: **no escribe nada** (RN-14), genera `datos/rechazos.csv` y sale con código 1.
4. Si todo está bien: escribe en una sola transacción y reporta `creados` y `actualizados` (por SKU).
5. `--dry-run` hace todo lo anterior sin escribir y muestra el resumen.
6. Si hay un solo negocio, `--negocio` es opcional; si hay más, es obligatorio.
7. Registra `Auditoria(accion="importar_catalogo")` con el resumen.
8. **Stock en la importación:** un producto nuevo se crea con el stock del archivo como saldo inicial (no genera `Movimiento`, porque no es una operación de mostrador). Un producto existente **no cambia de stock** por la importación: solo se actualizan nombre, categoría, proveedor, condición, precios, mínimos y flags. El stock se corrige con un ajuste desde la ficha, que sí deja movimiento.

---

## 10. Convenciones de interfaz

- **Moneda:** `$19.900` (punto de miles, sin decimales). Formato centralizado en el filtro `clp`, definido en `cuentas/templatetags/formato.py` y usado como `{% load formato %}` + `{{ valor|clp }}`. No se formatea dinero a mano en las plantillas.
- **Fechas:** `10-12-2026` y `10-12-2026 15:40`.
- **Badges de estado:** verde `Disponible`, ámbar `Stock bajo`, gris `Inactivo`, rojo `Agotado`, azul `Pieza única`, gris claro `Stock`.
- **Idioma:** español de Chile, sin anglicismos ("guardar", no "submit"; "producto", no "item").
- **Errores:** siempre junto al campo y en lenguaje del usuario; nunca "Error 500" ni nombres de tablas.
- **Confirmaciones:** las acciones destructivas o irreversibles usan un modal con el nombre del objeto.
- **Responsive:** usable en tablet de 10" y en teléfono; sin menús que se oculten.
- **Accesibilidad mínima:** contraste suficiente, foco visible, botones con texto (no solo iconos).

---

## 11. Pruebas exigidas

Ubicación: `inventario/tests/`, `ventas/tests/`, `tablero/tests/`, `cuentas/tests/`. Se ejecutan con `pytest -q`.

| ID | Test | Qué comprueba |
|---|---|---|
| T-01 | `test_login_valido_redirige_al_tablero` | Autenticación y redirección |
| T-02 | `test_login_fallido_mensaje_generico` | No revela si el email existe |
| T-03 | `test_vendedor_no_ve_costos` | RN-08 en la vista de producto |
| T-04 | `test_pieza_unica_no_admite_stock_mayor_a_uno` | RN-01, modelo y servicio |
| T-05 | `test_entrada_crea_movimiento_y_suma_stock` | RN-02, RN-18 |
| T-06 | `test_salida_mayor_al_stock_falla_y_no_crea_movimiento` | RN-02 |
| T-07 | `test_venta_calcula_total_y_descuenta_stock` | RN-03, RN-13 |
| T-08 | `test_venta_con_un_item_sin_stock_no_guarda_nada` | Atomicidad de RN-03 |
| T-09 | `test_venta_de_pieza_unica_cantidad_dos_falla` | RN-01 |
| T-10 | `test_folio_es_consecutivo_y_unico` | RN-04 |
| T-11 | `test_dos_ventas_simultaneas_de_la_misma_pieza_unica` | RN-01, RN-02 (concurrencia real con dos hilos y PostgreSQL) |
| T-12 | `test_anular_venta_repone_stock_y_no_borra` | RN-05 |
| T-13 | `test_anular_venta_de_dia_anterior_falla` | RN-05 |
| T-14 | `test_movimiento_no_se_puede_modificar` | RN-06 |
| T-15 | `test_catalogo_no_expone_costo_ni_inactivos` | RN-09, RN-12 |
| T-16 | `test_productos_se_filtran_por_negocio` | RN-07 |
| T-17 | `test_alertas_stock_bajo_incluye_solo_activos_no_unica` | RN-10 |
| T-18 | `test_stock_muerto_usa_60_dias` | RN-11 |
| T-19 | `test_importador_con_error_no_escribe_nada` | RN-14 |
| T-20 | `test_margen_historico_no_cambia_al_subir_costo` | RN-17 |
| T-21 | `test_venta_sin_usuario_no_es_posible` | RN-18 |
| T-22 | `test_sesion_expira_a_los_30_minutos_de_inactividad` | RN-15 |
| T-23 | `test_cinco_intentos_fallidos_bloquean_la_cuenta` | RN-16 (axes está activo en todos los entornos; ver §13) |

Reglas:

- Cada test crea sus propios datos; no depende del orden.
- Datos de prueba: nunca datos reales de personas.
- Cobertura objetivo: **70 % de `servicios.py`** en `inventario` y `ventas`.
- `pytest` debe pasar completo antes de considerar terminada cualquier tarea.
- **T-11 (concurrencia)** necesita `@pytest.mark.django_db(transaction=True)`, hilos reales y una conexión cerrada por hilo (`connection.close()` al terminar). No se puede simular con mocks.
- `pytest.ini` en la raíz:

```ini
[pytest]
DJANGO_SETTINGS_MODULE = config.settings.dev
python_files = tests.py test_*.py
addopts = -ra
```

---

## 12. Datos de demostración (`cargar_demo`)

`python manage.py cargar_demo` deja la base lista para una demostración:

- 1 negocio "JuegaConce", token `juegaconce`, color `#0E2841`.
- 2 usuarios: `dueno@juegaconce.cl` / `vendedor@juegaconce.cl`, contraseña `demo1234`.
- 6 categorías y 5 proveedores.
- 40 productos: 28 con stock por cantidad y 12 piezas únicas, con condición variada; 30 de ellos publicados en el catálogo.
- 25 ventas repartidas en los últimos 30 días, con canales distintos, una de ellas anulada.
- Movimientos coherentes con las ventas y con el stock actual.
- 3 productos bajo el mínimo y 4 sin movimiento en 60 días.

El comando debe ser idempotente: si ya existe el negocio con token `juegaconce`, **no crea nada** y termina con el mensaje "Los datos de demostración ya existen." Para empezar de cero en desarrollo, se borra la base local (`python manage.py flush --noinput` o recrear la base) y se vuelve a ejecutar. **No** se implementa borrado selectivo de datos.

---

## 13. Configuración y dependencias

`requirements.txt`:

```
Django>=6.1,<6.2
psycopg[binary]>=3.2
django-environ>=0.11
django-storages[s3]>=1.14
boto3>=1.35
Pillow>=10.4
whitenoise>=6.7
gunicorn>=23
django-axes>=7
pandas>=2.2
pytest>=8
pytest-django>=4.9
pytest-cov>=5
```

`settings/base.py` (resumen obligatorio):

```python
from datetime import timedelta

AUTH_USER_MODEL = "cuentas.Usuario"
LANGUAGE_CODE = "es-cl"
TIME_ZONE = "America/Santiago"
USE_TZ = True
SESSION_COOKIE_AGE = 30 * 60
SESSION_SAVE_EVERY_REQUEST = True
SESSION_EXPIRE_AT_BROWSER_CLOSE = True
LOGIN_URL = "/cuentas/login/"
LOGIN_REDIRECT_URL = "/"
LOGOUT_REDIRECT_URL = "/cuentas/login/"
X_FRAME_OPTIONS = "DENY"
SECURE_CONTENT_TYPE_NOSNIFF = True
CSRF_COOKIE_HTTPONLY = True

STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STATICFILES_DIRS = [BASE_DIR / "static"]
MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "media"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
        "OPTIONS": {"min_length": 10},
    },
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# django-axes (RN-16)
AXES_FAILURE_LIMIT = 5
AXES_COOLOFF_TIME = timedelta(minutes=15)
AXES_LOCKOUT_PARAMETERS = [["username", "ip_address"]]
AXES_RESET_ON_SUCCESS = True
```

`django-axes` requiere agregar `axes.middleware.AxesMiddleware` al **final** de `MIDDLEWARE`, `axes.backends.AxesStandaloneBackend` como **primer** backend de autenticación, y correr `python manage.py migrate` (crea sus tablas). En `prod.py` se activa; en `dev.py` puede quedar con `AXES_ENABLED = False` para no bloquear las pruebas manuales.

`WhiteNoise` requiere `whitenoise.middleware.WhiteNoiseMiddleware` en `MIDDLEWARE`, **inmediatamente después** de `SecurityMiddleware` y antes de `SessionMiddleware`.

El mensaje de bloqueo se muestra con `AXES_LOCKOUT_TEMPLATE = "cuentas/bloqueado.html"` (página simple con "Demasiados intentos. Intenta nuevamente en 15 minutos." y enlace al login). Sin esa plantilla, axes devuelve un 403 genérico.

`dev.py`: `DEBUG=True`, base de datos local, fotos en `MEDIA_ROOT` local.
`manage.py` fija `DJANGO_SETTINGS_MODULE = "config.settings.dev"`; `pytest.ini` usa el mismo módulo. En producción se sobreescribe con `DJANGO_SETTINGS_MODULE=config.settings.prod` (systemd o `.env`).
`prod.py`: `DEBUG=False`, `DATABASE_URL` de RDS, S3 para media, `SECURE_SSL_REDIRECT=True`, `SESSION_COOKIE_SECURE=True`, `CSRF_COOKIE_SECURE=True`, `ALLOWED_HOSTS` desde `.env`.

`prod.py` además define:

```python
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_HSTS_SECONDS = 31536000
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
CSRF_TRUSTED_ORIGINS = ["https://ordenapyme.cl", "https://www.ordenapyme.cl"]

STORAGES = {
    "default": {"BACKEND": "storages.backends.s3.S3Storage"},
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"},
}
AWS_S3_FILE_OVERWRITE = False
AWS_DEFAULT_ACL = None          # bucket privado; se usan URLs firmadas
AWS_QUERYSTRING_EXPIRE = 3600
```

`dev.py` usa `STORAGES` por defecto (disco local) y sirve `MEDIA_URL` con `static()` en `config/urls.py` solo cuando `DEBUG=True`.

`.env.example`:

```
SECRET_KEY=cambiar
DEBUG=False
DJANGO_SETTINGS_MODULE=config.settings.prod
ALLOWED_HOSTS=ordenapyme.cl,www.ordenapyme.cl
DATABASE_URL=postgres://usuario:clave@host:5432/ordenapyme
AWS_ACCESS_KEY_ID=
AWS_SECRET_ACCESS_KEY=
AWS_STORAGE_BUCKET_NAME=
AWS_S3_REGION_NAME=sa-east-1
```

Tailwind (v4, vía `package.json`): en desarrollo `npm run watch:css`; en despliegue `npm ci && npm run build:css`. Ambos compilan `static/css/input.css` → `static/css/app.css`, que no se versiona. `input.css` contiene solo `@import "tailwindcss";`.

Alpine.js: se descarga **una vez** a `static/js/alpine.min.js` (versión 3.x) y se sirve desde el proyecto. **No se usa CDN en producción.** Se carga con `defer` **antes** de `static/js/app.js`, que define los componentes (`x-data`).

---

## 14. Despliegue

1. Ubuntu 24.04 en EC2 t3.micro; security group 22/80/443. Node 20 LTS se instala **solo para compilar CSS** (no queda como servicio).
2. Swap de 2 GB y `vm.swappiness=10`.
3. PostgreSQL 16 en RDS `db.t4g.micro`, acceso solo desde la EC2.
4. Código en `/home/ubuntu/ordenapyme`, venv en `.venv`, `.env` con permisos 600.
5. `npm ci && npm run build:css`, `python manage.py migrate` y `python manage.py collectstatic --noinput`. El CSS se compila en el despliegue y no se versiona; Node solo se usa en este paso.
6. Gunicorn con `systemd` (`gunicorn.service`):

```ini
[Unit]
Description=OrdenaPyme (Gunicorn)
After=network.target

[Service]
User=ubuntu
WorkingDirectory=/home/ubuntu/ordenapyme
EnvironmentFile=/home/ubuntu/ordenapyme/.env
Environment=DJANGO_SETTINGS_MODULE=config.settings.prod
ExecStart=/home/ubuntu/ordenapyme/.venv/bin/gunicorn config.wsgi:application \
  --bind 127.0.0.1:8000 --workers 2 --max-requests 500 --timeout 30
Restart=always
RestartSec=3

[Install]
WantedBy=multi-user.target
```

7. Nginx como proxy inverso, `client_max_body_size 10M`, estáticos servidos desde `staticfiles/`, y cabecera `proxy_set_header X-Forwarded-Proto $scheme;` (obligatoria para `SECURE_PROXY_SSL_HEADER`).
8. `certbot --nginx -d ordenapyme.cl -d www.ordenapyme.cl`.
9. Verificación final: `/admin` responde por HTTPS, `DEBUG=False`, `python manage.py check --deploy` sin advertencias críticas.

Checklist previo al piloto:

- [ ] HTTPS activo y redirección desde HTTP.
- [ ] `DEBUG=False` y `SECRET_KEY` fuera del repositorio.
- [ ] Usuario de base sin privilegios de superusuario.
- [ ] Respaldo configurado y **restauración probada**.
- [ ] `cargar_demo` o catálogo real cargado.
- [ ] Los 5 flujos críticos recorridos a mano.

---

## 15. Seguridad y cumplimiento

| Tema | Medida |
|---|---|
| Contraseñas | PBKDF2 de Django, mínimo 10 caracteres, validadores activos |
| Sesiones | 30 min de inactividad, regeneración de ID al login |
| Acceso | Rol por vista + verificación de pertenencia al negocio |
| Datos personales | Solo nombre y email de usuarios; nada de clientes (Ley 21.719) |
| Registro | `Auditoria` de anulaciones e importaciones; `django-axes` guarda los intentos de acceso fallidos (Ley 21.663) |
| Respaldo | `pg_dump` diario a S3 + snapshot RDS, retención 7 días |
| Archivos | Bucket privado, URLs firmadas, fotos ≤ 5 MB |
| Producción | `DEBUG=False`, HTTPS obligatorio, cabeceras de seguridad activas |

---

## 16. Fuera de alcance

Todo lo listado en §1.5. Además: API pública, integraciones externas por webhook, exportación contable, roles personalizados, notificaciones automáticas, edición masiva de precios, historial de cambios de precio distinto de `Auditoria`.

---

## 17. Definición de terminado

Una tarea está terminada cuando:

- [ ] Funciona en desarrollo con datos de demostración.
- [ ] Cumple las reglas RN asociadas.
- [ ] Tiene el test de §11 correspondiente y `pytest -q` pasa completo.
- [ ] No hay lógica de negocio en vistas ni plantillas.
- [ ] Respeta el filtro por negocio.
- [ ] `python manage.py check` sin errores.
- [ ] Los textos visibles están en español y sin jerga técnica.

Verificación global antes de entregar:

```bash
python manage.py check
python manage.py makemigrations --check --dry-run
pytest -q
pytest --cov=inventario --cov=ventas --cov-report=term-missing
python manage.py importar_catalogo --archivo datos/ejemplo.csv --dry-run
```

---

## 18. Decisiones ya tomadas (no reabrir)

| Decisión | Valor | Motivo |
|---|---|---|
| Framework | Django 6.1 con plantillas propias | Un solo lenguaje; admin y auth incluidos |
| Frontend | Tailwind CLI + Alpine.js | Sin build pesado ni SPA |
| Base de datos | PostgreSQL 16 | Transacciones reales para el stock |
| Dinero | Enteros en pesos | Sin errores de coma flotante |
| Multi-negocio | `negocio_id` desde el inicio, sin panel multi-tenant | Preparado, no construido |
| Folio | Consecutivo por negocio, con bloqueo | Evita duplicados |
| Concurrencia | `select_for_update()` + constraints | El bug más caro posible |
| Anulación | Solo mismo día, con reposición | Simplicidad contable |
| Histórico de costo | Copiado en el ítem de venta | El margen del pasado no cambia |
| Descartado | Docker, Celery, Redis, React, API REST, app móvil | Un desarrollador, 400 productos |

Este documento no incluye cronograma: la prioridad la define `AGENTS.md` §2 y la sección §1.4.
