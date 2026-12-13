# Backend: Django + DRF

Lee primero el `CLAUDE.md` de la raíz. Este backend sirve la API de la web, el copiloto en vivo (Bedrock), las suscripciones SMS y el admin. **No** genera el pronóstico diario: eso lo hace el pipeline (Step Functions + Lambdas) y Django solo lo importa.

## Stack
- Python 3.12, Django 5.2 LTS, Django REST Framework, GeoDjango (`django.contrib.gis`), `psycopg` 3.
- `django-environ` para la configuración, `boto3` para AWS, `gunicorn` en producción.
- Tests: `pytest`, `pytest-django`, `factory_boy`, `moto` para simular AWS. Lint y formato: `ruff`.
- Despliegue: AWS Elastic Beanstalk (Python). Config en `.ebextensions/` y `Procfile`.

## Estructura
```
backend/
  config/          settings/{base,local,prod}.py, urls.py, wsgi.py
  apps/
    territorio/    provincia, municipio, foco_calor, clima_diario
    riesgo/        modelo_version, ejecucion_pipeline, prediccion_*, recomendacion*, resumen_operativo, importación
    copiloto/      consulta_copiloto, servicio de Bedrock
    alertas/       suscriptor, suscripcion, alerta_enviada, servicio de SNS
  common/          utilidades: zona horaria, permisos, paginación, errores
  tests/
```

## Base de datos (regla más importante)
- El esquema lo define `db/alerta_chaqueo.sql`, no las migraciones de Django.
- Todos los modelos de dominio llevan `class Meta: managed = False` y `db_table` igual al nombre real de la tabla. Los modelos se generan con `inspectdb` y se ajustan a mano (por ejemplo, tipos de geometría).
- Las migraciones de Django solo crean las tablas propias de Django (`auth`, `admin`, `sessions`, `contenttypes`).
- No escribas lógica que ya hacen los triggers: el nivel de riesgo (`trg_prediccion_nivel`), el municipio y la fecha local de un foco (`trg_foco_municipio`) y la hora de fin de una ejecución.
- Reutiliza las vistas en vez de recrear joins: `v_mapa_riesgo`, `v_factores_texto`, `v_alertas_por_enviar`, `v_ranking_operativo`. Mapéalas como modelos de solo lectura (`managed = False`).
- Las importaciones del pipeline son upserts idempotentes sobre `uq_prediccion (municipio_id, fecha_objetivo)` y `uq_recomendacion`, dentro de `transaction.atomic()`. Reprocesar un día nunca duplica filas.
- Después de importar, ejecuta `REFRESH MATERIALIZED VIEW CONCURRENTLY analitica.fact_riesgo_diario`.
- Evita N+1: `select_related`, `prefetch_related` y consultas a las vistas.

## Endpoints
| Método y ruta | CU | Notas |
| --- | --- | --- |
| `GET /api/riesgo?fecha=AAAA-MM-DD` | CU-01, CU-06 | GeoJSON FeatureCollection desde `v_mapa_riesgo`. Sin fecha = mañana en `America/La_Paz`. Si no hay datos, usa `fn_fecha_disponible` y devuelve `fecha_real` y `es_respaldo: true`. Geometría simplificada (`ST_SimplifyPreserveTopology`) y caché de 10 minutos. |
| `GET /api/riesgo/fechas` | CU-06 | Fechas con datos, para el selector del replay |
| `GET /api/municipios` | CU-02 | Lista liviana (id, nombre, provincia) para el buscador |
| `GET /api/municipios/{id}/riesgo?fecha=&perfil=` | CU-02 | Nivel, probabilidad, 3 factores en texto (`v_factores_texto`), recomendación del perfil con sus acciones, clima |
| `GET /api/focos?fecha=` | CU-06 | Focos reales del día siguiente como GeoJSON de puntos |
| `POST /api/copiloto` | CU-05 | `{municipio_id, perfil, fecha, pregunta}`. Respuesta en streaming (SSE). Límite de 20 por hora por cliente |
| `POST /api/suscripciones` y `POST /api/suscripciones/verificar` | CU-08 | Alta y verificación del número con SNS |
| `GET /api/operaciones/ranking?fecha=` | CU-10 | Desde `v_ranking_operativo`, más `resumen_operativo`. Requiere grupo "Operador" |
| `POST /internal/import` | CU-03, CU-04 | Solo para Step Functions. Header `X-Import-Token` comparado con `hmac.compare_digest` contra el valor de SSM. Body `{fecha_objetivo, s3_prefix}` |
| `GET /health` | - | Para el health check de Beanstalk: responde 200 y prueba la BD |

Errores con el formato `{"error": {"codigo": "...", "mensaje": "texto para el usuario"}}`.

## Copiloto con Bedrock (CU-05)
- `bedrock-runtime` con la API **Converse** / `converse_stream`. El modelo sale de `BEDROCK_MODEL_ID` (por defecto `us.amazon.nova-lite-v1:0`; los modelos de terceros como Claude se cobran por Marketplace y los créditos podrían no cubrirlos) y el guardrail de `BEDROCK_GUARDRAIL_ID` y `BEDROCK_GUARDRAIL_VERSION`.
- El contexto se arma solo desde la BD: riesgo de la fecha, factores, recomendación y clima pronosticado. Nunca le pases al modelo datos que no vengan de la BD.
- Prompt del sistema en `apps/copiloto/prompts.py`, versionado. Debe decir: responde en español simple, en máximo 120 palabras; cita la fecha de los datos; más allá de mañana es orientativo; nunca recomiendes quemar sin autorización de la ABT.
- Antes de llamar a Bedrock revisa `fn_consultas_ultima_hora(cliente_hash) < 20`. Si se supera, responde 429 con un mensaje amable.
- `cliente_hash` = sha256 de IP + user agent + `SECRET_KEY`. Nunca guardes la IP.
- Guarda cada consulta en `consulta_copiloto`, con tokens, latencia y si el guardrail la bloqueó.
- Si Bedrock falla o hay timeout (10 s), responde con la recomendación ya guardada del día y `origen: "respaldo"`.

## SNS (CU-08, CU-09)
- Números en formato E.164 (`+591XXXXXXXX`), validados igual que el CHECK de la BD.
- SMS de 160 caracteres como máximo, sin tildes ni emojis (para que no se partan en varios mensajes).
- En sandbox solo llegan a números verificados. No intentes saltarte esa restricción.

## Configuración (.env.example)
```
DJANGO_SETTINGS_MODULE=config.settings.local
SECRET_KEY=
DATABASE_URL=postgis://postgres:postgres@localhost:5432/alerta_chaqueo
AWS_REGION=us-east-1
S3_BUCKET=
BEDROCK_MODEL_ID=us.amazon.nova-lite-v1:0
BEDROCK_GUARDRAIL_ID=
BEDROCK_GUARDRAIL_VERSION=
IMPORT_TOKEN_PARAM=/alerta-chaqueo/import-token
ALLOWED_HOSTS=localhost
```
En producción `DEBUG=False`, `SECURE_PROXY_SSL_HEADER`, `CSRF_TRUSTED_ORIGINS` con el dominio de Amplify y logs en JSON hacia stdout (CloudWatch).

## Comandos
```
make dev        # runserver con settings.local
make test       # pytest -q
make lint       # ruff check . && ruff format --check .
python manage.py inspectdb --database default > /tmp/models.py   # para regenerar modelos
eb deploy       # despliegue a Elastic Beanstalk
```

## Tests
- La BD de test se crea cargando `db/alerta_chaqueo.sql` en un fixture de sesión (no con migraciones). Corre contra PostGIS en Docker.
- Cada endpoint tiene al menos: caso feliz, caso sin datos y caso de validación.
- Bedrock y SNS siempre simulados (`moto` o `unittest.mock`). Ningún test llama a AWS de verdad.
- Antes de decir que algo está listo: `make lint && make test`.

## No hacer
- No cambiar `managed = False` ni correr `makemigrations` sobre las apps de dominio.
- No llamar a Bedrock en endpoints GET del mapa o del detalle: esas recomendaciones ya están precalculadas.
- No exponer `/internal/*` sin el token. No desactivar CSRF de forma global.
- No agregar dependencias pesadas (Celery, Redis) sin acordarlo: para la hackathon no hacen falta.
