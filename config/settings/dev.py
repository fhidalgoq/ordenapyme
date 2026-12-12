"""Configuración de desarrollo local.

DEBUG=True y base de datos SQLite local (plan.md §13).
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
