"""Configuración de desarrollo local.

DEBUG=True, base de datos SQLite local y django-axes desactivado para no
bloquear las pruebas manuales (plan.md §13).
"""

from .base import *  # noqa: F401,F403

DEBUG = True

ALLOWED_HOSTS = ["localhost", "127.0.0.1", "[::1]"]

# Base de datos local (SQLite); se puede sobreescribir con DATABASE_URL en .env.
DATABASES = {
    "default": env.db(
        "DATABASE_URL",
        default=f"sqlite:///{BASE_DIR / 'db.sqlite3'}",  # noqa: F405
    ),
}

# En dev no bloqueamos cuentas por intentos fallidos (RN-16 se prueba en prod).
AXES_ENABLED = False