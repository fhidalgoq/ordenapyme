// OrdenaPyme — componentes Alpine (plan.md §7.7).
// El buscador de la nueva venta filtra en memoria, sin API: los productos
// llegan como JSON embebido por la vista y el carrito vuelve por un campo
// oculto que se sincroniza con `carrito`.

function leerJsonScript(id) {
  const el = document.getElementById(id);
  if (!el) return null;
  try {
    return JSON.parse(el.textContent);
  } catch (e) {
    return null;
  }
}

document.addEventListener("alpine:init", () => {
  Alpine.data("ventaNueva", () => ({
    q: "",
    productos: leerJsonScript("productos-disponibles") || [],
    carrito: leerJsonScript("carrito-inicial") || [],

    get resultados() {
      const texto = this.q.trim().toLowerCase();
      if (!texto) return [];
      return this.productos
        .filter(
          (p) =>
            p.nombre.toLowerCase().includes(texto) ||
            p.sku.toLowerCase().includes(texto),
        )
        .slice(0, 10);
    },

    get total() {
      return this.carrito.reduce((acc, l) => acc + l.precio * l.cantidad, 0);
    },

    enCarrito(productoId) {
      return this.carrito.some((l) => l.producto_id === productoId);
    },

    agregar(producto) {
      const linea = this.carrito.find(
        (l) => l.producto_id === producto.id,
      );
      if (producto.pieza_unica) {
        // Pieza única: cantidad fija en 1 (§7.7 paso 2).
        if (!linea) {
          this.carrito.push({
            producto_id: producto.id,
            sku: producto.sku,
            nombre: producto.nombre,
            precio: producto.precio_venta,
            pieza_unica: true,
            cantidad: 1,
          });
        }
        return;
      }
      if (linea) {
        linea.cantidad += 1;
      } else {
        this.carrito.push({
          producto_id: producto.id,
          sku: producto.sku,
          nombre: producto.nombre,
          precio: producto.precio_venta,
          pieza_unica: false,
          cantidad: 1,
        });
      }
    },

    quitar(indice) {
      this.carrito.splice(indice, 1);
    },

    cambiarCantidad(indice, delta) {
      const linea = this.carrito[indice];
      if (!linea || linea.pieza_unica) return;
      const nueva = linea.cantidad + delta;
      if (nueva >= 1) linea.cantidad = nueva;
    },

    // Sincroniza el carrito con el campo oculto del formulario.
    sincronizar() {
      const input = document.getElementById("id_carrito");
      if (!input) return;
      input.value = JSON.stringify(
        this.carrito.map((l) => ({
          producto_id: l.producto_id,
          cantidad: l.cantidad,
        })),
      );
    },

    init() {
      this.$watch("carrito", () => this.sincronizar(), { deep: true });
      this.sincronizar();
    },
  }));
});