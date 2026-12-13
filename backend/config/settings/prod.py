"""Configuracion de produccion para AWS Elastic Beanstalk."""

import glob
import json
import logging
import sys
from pathlib import Path

from .base import *  # noqa: F401,F403
from .base import env

DEBUG = False
ALLOWED_HOSTS = env.list(
    "ALLOWED_HOSTS", default=[".elasticbeanstalk.com", ".amplifyapp.com", "localhost", "127.0.0.1"]
)

SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
CSRF_TRUSTED_ORIGINS = env.list("CSRF_TRUSTED_ORIGINS", default=[])
SESSION_COOKIE_SECURE = env.bool("SESSION_COOKIE_SECURE", default=True)
CSRF_COOKIE_SECURE = env.bool("CSRF_COOKIE_SECURE", default=True)

IMPORT_TOKEN_PARAM = env("IMPORT_TOKEN_PARAM", default="/alerta-chaqueo/import-token")


def _buscar_lib(patron: str) -> str | None:
    for base in sys.path:
        if "site-packages" in base:
            coincidencias = sorted(glob.glob(str(Path(base) / patron)))
            if coincidencias:
                return coincidencias[0]
    return None


if not env("GDAL_LIBRARY_PATH", default="") and not Path("/usr/lib64/libgdal.so").exists():
    _gdal = _buscar_lib("*.libs/libgdal*.so*")
    if _gdal:
        GDAL_LIBRARY_PATH = _gdal

if not env("GEOS_LIBRARY_PATH", default="") and not Path("/usr/lib64/libgeos_c.so").exists():
    _geos = _buscar_lib("*.libs/libgeos_c*.so*")
    if _geos:
        GEOS_LIBRARY_PATH = _geos


class _JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "nivel": record.levelname,
            "logger": record.name,
            "mensaje": record.getMessage(),
        }
        if record.exc_info:
            payload["excepcion"] = self.formatException(record.exc_info)
        return json.dumps(payload, ensure_ascii=False)


LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {"json": {"()": _JsonFormatter}},
    "handlers": {"stdout": {"class": "logging.StreamHandler", "stream": sys.stdout, "formatter": "json"}},
    "root": {"handlers": ["stdout"], "level": "INFO"},
}
