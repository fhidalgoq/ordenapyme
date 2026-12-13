"""Configuración de producción (EC2 + RDS + S3).

plan.md §13 y §14. Nunca se edita este archivo para "probar algo".
"""

from .base import *  # noqa: F401,F403

# Sin SECRET_KEY el arranque debe fallar, no usar una clave conocida.
SECRET_KEY = env("SECRET_KEY")

DEBUG = False

ALLOWED_HOSTS = env("ALLOWED_HOSTS", default="").split(",")

# Base de datos PostgreSQL administrada (RDS).
DATABASES = {
    "default": env.db(),
}

# ---------------------------------------------------------------------------
# Seguridad HTTPS / HSTS
# ---------------------------------------------------------------------------

SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_SSL_REDIRECT = True
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_HSTS_SECONDS = 31536000
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = True

CSRF_TRUSTED_ORIGINS = ["https://ordenapyme.cl", "https://www.ordenapyme.cl"]

# ---------------------------------------------------------------------------
# Almacenamiento: S3 para media, WhiteNoise con manifest para estáticos.
# ---------------------------------------------------------------------------

STORAGES = {
    "default": {"BACKEND": "storages.backends.s3.S3Storage"},
    "staticfiles": {
        "BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"
    },
}

AWS_S3_FILE_OVERWRITE = False
AWS_DEFAULT_ACL = None  # bucket privado; se usan URLs firmadas
AWS_QUERYSTRING_EXPIRE = 3600