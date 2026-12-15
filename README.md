# OrdenaPyme

Aplicación web de **inventario y ventas** para negocios de retail especializado (juguetes, coleccionables y artículos usados). Permite controlar qué hay en bodega, qué se vendió y qué requiere reposición sin depender de planillas ni cuadernos.

> Proyecto desarrollado en el marco de la asignatura **Taller de Proyecto de Especialidad (AIEP)**.

---

## Problema que resuelve

En tiendas de retail especializado conviven dos naturalezas de inventario dentro del mismo catálogo:

- **Stock por cantidad**: productos con múltiples unidades iguales (por ejemplo, cajas selladas o sobres).
- **Pieza única**: artículos irrepetibles o usados (por ejemplo, un coleccionable o consola usada) donde existe una sola unidad con condición, precio y estado propios.

**OrdenaPyme** modela ambos casos de forma explícita con historial inmutable de movimientos, ventas transaccionales y control de acceso por rol.

---

## Funcionalidades principales (v1.0)

- **Autenticación y roles**: Login por correo y contraseña con bloqueo tras 5 intentos fallidos (`django-axes`). Roles `admin` (dueño: acceso total) y `vendedor` (inventario, ventas y alertas, sin acceso a costos, anulaciones ni configuración).
- **Gestión de inventario**: CRUD de productos con SKU único por negocio, categoría, proveedor, condición (nuevo/usado/reacondicionado), costo, precio, foto, stock, stock mínimo y marca de `pieza_unica`.
- **Movimientos inmutables**: Registro de entradas, salidas (merma, regalo, uso interno) y ajustes por conteo físico.
- **Ventas transaccionales**: Venta multi-ítem con canal de venta (`tienda`, `instagram`, `whatsapp`, `otro`), folio consecutivo protegido (`V-000001`) y descuento atómico de stock.
- **Anulación controlada**: Anulación de ventas del mismo día con reposición automática de stock y registro en auditoría.
- **Alertas y tablero**: Indicadores de ventas, margen, ticket promedio, productos más vendidos, rotación, stock bajo y stock sin movimiento.
- **Catálogo público**: Enlace compartible por token (`/catalogo/<token>/`) sin login y sin exponer costos ni stock exacto.
- **Importación CSV y demo**: Comando de importación masiva con validación previa y reporte de rechazos, además de datos de demostración (`cargar_demo`).

---

## Stack tecnológico

| Capa | Tecnología |
|---|---|
| Backend | Python + Django 6.1 (arquitectura Vista → Form → Servicio → ORM) |
| Base de datos | SQLite (desarrollo) / PostgreSQL 16 (producción) |
| Frontend | Django Templates + Tailwind CSS (`@tailwindcss/cli` 4.1) + Alpine.js |
| Autenticación | `AUTH_USER_MODEL = cuentas.Usuario` + `django-axes` |
| Almacenamiento | Almacenamiento local en dev / AWS S3 privado con URLs firmadas en producción |
| Estáticos y servidor | WhiteNoise + Gunicorn + Nginx + systemd (EC2 Ubuntu 24.04) |
| Pruebas | `pytest` + `pytest-django` + `pytest-cov` (81 tests pasando, 1 omitido por requerir PostgreSQL real) |

---

## Estructura del repositorio

```text
config/          Configuración base/dev/prod, URLs raíz, WSGI/ASGI
cuentas/         Negocio, Usuario, middleware multi-tenant, autenticación y roles
inventario/      Categorías, proveedores, productos, movimientos, catálogo público e importador CSV
ventas/          Ventas, ítems de venta, auditoría y folios consecutivos
tablero/         Tablero de métricas y alertas de stock
templates/       Plantillas HTML (base.html y vistas por módulo)
static/          Fuentes CSS de Tailwind (input.css)
datos/           CSV de ejemplo para importación
deploy/          nginx.conf, ordenapyme.service y guía de despliegue (deploy/despliegue.md)
```

---

## Ejecución en local

1. **Clonar el repositorio y crear entorno virtual**

   ```bash
   git clone https://github.com/fhidalgoq/ordenapyme.git
   cd ordenapyme
   python -m venv .venv
   ```

   Activar el entorno virtual:
   - Linux/macOS: `source .venv/bin/activate`
   - Windows (PowerShell): `.venv\Scripts\Activate.ps1`

2. **Instalar dependencias y compilar CSS**

   ```bash
   pip install -r requirements.txt
   npm install
   npm run build:css
   ```

3. **Migrar base de datos y cargar datos de demostración**

   ```bash
   python manage.py migrate
   python manage.py cargar_demo
   ```

4. **Iniciar el servidor de desarrollo**

   ```bash
   python manage.py runserver
   ```

   Disponible en `http://127.0.0.1:8000`.

---

## Comandos útiles

- **Ejecutar pruebas**:
  ```bash
  pytest -q
  ```
- **Importar catálogo desde CSV**:
  ```bash
  python manage.py importar_catalogo --archivo datos/ejemplo.csv --negocio 1 --dry-run
  ```
- **Variables de entorno (producción)**: ver plantilla en [`.env.example`](.env.example) y guía completa en [`deploy/despliegue.md`](deploy/despliegue.md).
