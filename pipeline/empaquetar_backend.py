"""Arma data/despliegue/backend.zip para Elastic Beanstalk (Docker): Dockerfile, backend/ y db/."""

import zipfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
SALIDA = RAIZ / "data" / "despliegue" / "backend.zip"
OMITIR = {"__pycache__", ".pytest_cache", ".ruff_cache", ".venv", "tests", ".ebextensions", "Dockerfile", "Dockerfile.prod", "Procfile"}

with zipfile.ZipFile(SALIDA, "w", zipfile.ZIP_DEFLATED) as z:
    z.write(RAIZ / "backend" / "Dockerfile.prod", "Dockerfile")
    for p in (RAIZ / "backend").rglob("*"):
        if p.is_file() and not (set(p.relative_to(RAIZ / "backend").parts) & OMITIR):
            z.write(p, p.relative_to(RAIZ).as_posix())
    z.write(RAIZ / "db" / "alerta_chaqueo.sql", "db/alerta_chaqueo.sql")
    z.write(RAIZ / "data" / "despliegue" / "demo.sql.gz", "db/demo.sql.gz")
print(SALIDA, SALIDA.stat().st_size)
