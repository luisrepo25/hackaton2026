#!/bin/sh
# Primera vez: carga el esquema y los datos de la demo (septiembre 2024) si la BD esta vacia.
set -e
URL=$(echo "$DATABASE_URL" | sed 's#^postgis://#postgresql://#')
if [ "$(psql "$URL" -Atc "select to_regclass('public.municipio') is not null")" != "t" ]; then
  echo "BD vacia: cargando datos de la demo..."
  gunzip -c /db/demo.sql.gz | PGOPTIONS='-c session_replication_role=replica' psql "$URL" -q -1 -v ON_ERROR_STOP=1 -o /dev/null
fi
python manage.py migrate --noinput
exec gunicorn config.wsgi:application --bind 0.0.0.0:8000 --workers 2 --threads 2 --timeout 60
