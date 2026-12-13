"""La BD de test se crea cargando db/alerta_chaqueo.sql y las migraciones de db/migrations (no las de Django).
Corre contra el PostGIS de Docker. Ningun test llama a AWS."""

import os
from pathlib import Path

import psycopg
import pytest
from django.conf import settings
from django.core.cache import cache
from django.db import connections

NOMBRE_BD = "test_alerta_chaqueo"
DIR_SQL = Path(os.environ.get("DB_SQL_DIR") or Path(__file__).resolve().parents[2] / "db")


@pytest.fixture(scope="session")
def django_db_setup(django_db_blocker):
    cfg = settings.DATABASES["default"]
    conexion = {"host": cfg["HOST"], "port": cfg["PORT"] or 5432, "user": cfg["USER"], "password": cfg["PASSWORD"]}
    with psycopg.connect(**conexion, dbname="postgres", autocommit=True) as admin:
        admin.execute(f"DROP DATABASE IF EXISTS {NOMBRE_BD} WITH (FORCE)")
        admin.execute(f"CREATE DATABASE {NOMBRE_BD}")
    with psycopg.connect(**conexion, dbname=NOMBRE_BD, autocommit=True) as bd:
        for archivo in [DIR_SQL / "alerta_chaqueo.sql", *sorted((DIR_SQL / "migrations").glob("*.sql"))]:
            bd.execute(archivo.read_text(encoding="utf-8"))
    with django_db_blocker.unblock():
        connections["default"].close()
        settings.DATABASES["default"]["NAME"] = NOMBRE_BD
        connections["default"].settings_dict["NAME"] = NOMBRE_BD
    yield
    with django_db_blocker.unblock():
        connections["default"].close()
    with psycopg.connect(**conexion, dbname="postgres", autocommit=True) as admin:
        admin.execute(f"DROP DATABASE IF EXISTS {NOMBRE_BD} WITH (FORCE)")


@pytest.fixture(autouse=True)
def limpiar_cache():
    cache.clear()
    yield
    cache.clear()
