# Contexto de construccion: la raiz del repo (ver docker-compose.yml), para poder copiar db/ y usarla en los tests.
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
RUN apt-get update && apt-get install -y --no-install-recommends gdal-bin libgdal-dev libgeos-dev libproj-dev \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY backend/requirements.txt backend/requirements-dev.txt ./
RUN pip install --no-cache-dir -r requirements-dev.txt
COPY backend/ .
COPY db/ /db/
ENV DB_SQL_DIR=/db
EXPOSE 8000
CMD ["python", "manage.py", "runserver", "0.0.0.0:8000"]
