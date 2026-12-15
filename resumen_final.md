# OrdenaPyme — Resumen final del proyecto

## 1. Qué es

**OrdenaPyme** es una aplicación web de **inventario y ventas** para negocios de retail especializado (juguetes, coleccionables, usados). Permite saber qué se tiene, qué se vendió y qué hay que reponer, sin planillas ni cuadernos.

El problema central que resuelve: en este rubro conviven dos naturalezas de inventario en la misma bodega:

- **Stock por cantidad**: una caja de LEGO con seis unidades, veinte cartas iguales.
- **Pieza única**: un Funko o una consola usada; existe una sola y vale una sola.

Los sistemas genéricos asumen cantidad y no distinguen ambos casos. OrdenaPyme los separa dentro del mismo catálogo, con estado, foto, precio, condición e historial de movimientos.

**Negocio piloto:** JuegaConce (Concepción), ~400 productos, 2 usuarios. El MVP **no usa ningún LLM**; el nombre del repositorio es solo una referencia.

## 2. Usuarios y roles

| Rol | Puede | No puede |
|---|---|---|
| `admin` (dueño) | Todo: productos, costos, ventas, anulación, configuración, usuarios | — |
| `vendedor` | Ver inventario, vender, consultar alertas | Ver costos, editar productos, anular ventas, configuración |

El cliente final no tiene cuenta: solo ve el **catálogo público** por enlace con token.

## 3. Alcance (versión 1.0)

### Entra
1. Login con email y contraseña, dos roles, bloqueo tras 5 intentos fallidos.
2. CRUD de productos con SKU, categoría, proveedor, condición, costo, precio, foto, stock y stock mínimo.
3. Distinción explícita **pieza única** vs **stock por cantidad**.
4. Movimientos: entrada, salida (merma/regalo/uso interno) y ajuste por conteo físico.
5. Venta con varios ítems, canal de venta, folio consecutivo y descuento de stock transaccional.
6. Anulación de venta del mismo día, con reposición de stock.
7. Alertas de stock bajo y productos sin movimiento (stock muerto).
8. Tablero del período: ventas, margen, ticket promedio, top vendidos, rotación.
9. Catálogo público por enlace, sin login, con la marca del negocio.
10. Importación de catálogo desde CSV con validación previa y reporte de rechazos.
11. Datos de demostración (`cargar_demo`) para probar sin cargar el catálogo real.

### No entra (lista cerrada)
Facturación electrónica, pagos en línea, integraciones con marketplaces, contabilidad, multi-sucursal, app móvil nativa, notificaciones push o por correo, analítica predictiva, migración histórica desde la planilla actual. Tampoco se usaron Docker, Celery, Redis ni SPA: es un monolito Django clásico.

## 4. Stack tecnológico

| Capa | Tecnología |
|---|---|
| Backend | Python + **Django 6.1** (monolito en capas: Vista → Form → Servicio → ORM) |
| Base de datos | SQLite en desarrollo; **PostgreSQL 16** (RDS) en producción |
| Frontend | Plantillas Django + **Tailwind CSS** (compilado con Node/npm solo en build) + Alpine.js |
| Autenticación | Sistema de usuarios propio (`AUTH_USER_MODEL = cuentas.Usuario`) + `django-axes` para bloqueo |
| Archivos | Fotos ≤ 5 MB; S3 privado con URLs firmadas en producción |
| Estáticos | WhiteNoise (manifest) + nginx en producción |
| Servidor | Gunicorn + systemd, proxy inverso nginx, HTTPS con certbot (EC2 Ubuntu 24.04) |
| Pruebas | pytest + pytest-django + pytest-cov (**81 tests pasando**, 1 omitido: requiere PostgreSQL real) |

## 5. Modelo de datos (resumen)

- **`cuentas.Negocio`**: la tienda; dueña de todos los datos, con `token` para el catálogo público.
- **`cuentas.Usuario`**: usuario propio con rol (`admin`/`vendedor`) y pertenencia al negocio (`ParaNegocio`).
- **`inventario.Categoria`, `Proveedor`, `Producto`, `Movimiento`**:
  - `Producto`: SKU único por negocio, condición (nuevo/usado/reacondicionado), costo, precio, stock, stock mínimo, foto, `pieza_unica`.
  - `Movimiento`: registro **inmutable** de cambios de stock (entrada/salida/ajuste).
- **`ventas.Venta`, `VentaItem`, `Auditoria`**:
  - `Venta`: folio consecutivo por negocio (`V-000001`), canal (tienda/instagram/whatsapp/otro), estado.
  - `VentaItem`: copia precio y costo del momento, para que el margen histórico no cambie.
  - `Auditoria`: registro de acciones sensibles (anulaciones, importaciones).

Todas las tablas de negocio llevan `negocio_id` (salvo `VentaItem`, que hereda por la venta), y toda consulta pasa por el manager `ParaNegocio` + middleware `request.negocio`.

## 6. Reglas de negocio clave (RN)

Las reglas viven en **servicios y base de datos**, no solo en la interfaz:

- **Stock nunca negativo** (`CheckConstraint` + servicio con `select_for_update()`).
- **Pieza única**: stock máximo 1, validado en modelo, constraint y servicios.
- **Venta transaccional**: descuenta stock y crea movimientos en una sola transacción; si un ítem falla, no se guarda nada.
- **Folio consecutivo protegido**: bloqueo del negocio + restricción `unique` + reintento (nunca `MAX(folio)+1` sin protección).
- **Anulación solo el mismo día**, repone stock y marca la venta (no la borra).
- **Movimientos inmutables**: se crean, no se editan ni borran.
- **Aislamiento por negocio** en toda consulta; vendedor sin acceso a costos ni configuración.
- **Catálogo público** que no expone costo, stock exacto ni datos internos.
- **Dinero en pesos enteros** (`PositiveIntegerField`, nunca float); zona horaria America/Santiago.
- **Sesión de 30 minutos**; bloqueo de cuenta 15 minutos tras 5 intentos fallidos (django-axes).

## 7. Estructura del proyecto

```
config/          Settings base/dev/prod, urls raíz, wsgi/asgi
cuentas/         Negocio, Usuario, middleware por negocio, login/logout, mixins de rol, admin
inventario/      Modelos, servicios (entrada/salida/ajuste), CRUD, catálogo público, importador CSV
ventas/          Venta/VentaItem/Auditoria, servicios (folio, venta, anulación), vistas
tablero/         Servicios y vistas del tablero (/) y alertas (/alertas/)
templates/       base.html + plantillas por app (español de Chile, filtro clp para montos)
static/, datos/  CSS fuente (Tailwind), CSV de ejemplo
deploy/          nginx.conf, ordenapyme.service (systemd), despliegue.md con checklist
```

### Rutas principales
- `/` tablero · `/alertas/` alertas
- `/cuentas/login/`, `/cuentas/logout/`
- `/productos/` lista, alta, edición, ficha, publicar/desactivar; `/movimientos/`; entrada/salida/ajuste por producto
- `/ventas/` listado, `/ventas/nueva/`, detalle y anulación
- `/catalogo/<token>/` catálogo público sin login
- `/configuracion/` configuración del negocio (solo admin)

## 8. Comandos de datos

- `python manage.py cargar_demo`: deja la base lista con datos de demostración (negocio JuegaConce, ~400 productos demo).
- `python manage.py importar_catalogo --archivo datos/ejemplo.csv --negocio 1 [--dry-run]`: importa catálogo desde CSV; valida todo el archivo antes de escribir y genera reporte de rechazos.

## 9. Pruebas

Suite con **82 tests** (81 pasan, 1 omitido): cubre modelos y constraints, servicios transaccionales (bloqueo, folio, anulación), vistas y permisos por rol/negocio, sesiones, bloqueo de accesos, catálogo público e importador CSV. El test omitido (T-11) requiere PostgreSQL real porque SQLite ignora `select_for_update()`.

## 10. Despliegue

Producción en **AWS**: EC2 t3.micro (Ubuntu 24.04) + RDS PostgreSQL 16 + S3 privado. Gunicorn corre bajo systemd escuchando solo en localhost; nginx hace de proxy inverso con HTTPS (certbot), sirve los estáticos y limita subidas a 10 MB. La guía completa, los respaldos (`pg_dump` diario a S3 + snapshots RDS) y el **checklist previo al piloto** están en `deploy/despliegue.md`.

## 11. Cómo ejecutarlo en local

```bash
python -m venv .venv && source .venv/Scripts/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python manage.py migrate
python manage.py cargar_demo        # datos de demostración
python manage.py runserver          # http://127.0.0.1:8000
pytest -q                           # suite de pruebas
```

Superusuario de prueba conservado en la base local: `admin@ordenapyme.cl`.

## 12. Estado del proyecto

**Construcción completa (P0–P12).** Los 13 pasos del plan se implementaron y verificaron uno por uno, con commits convencionales por paso. Queda pendiente solo lo que no es código: aprovisionar la infraestructura real en AWS, cargar el catálogo definitivo y recorrer los 5 flujos críticos del checklist antes de activar el piloto.