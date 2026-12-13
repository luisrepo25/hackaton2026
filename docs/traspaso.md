# Traspaso para otro agente (sábado 12/12/2026, noche)

Lee primero `CLAUDE.md`, `backend/CLAUDE.md` y `frontend/CLAUDE.md`. Responde en español. El usuario presenta el **lunes como máximo**.
Reglas del usuario: **sin commits** (no hay ningún commit hecho), nunca escribir claves en archivos, avisar el CU-XX antes de programar, perfil AWS `alerta` (us-east-1, bucket `alerta-chaqueo-677265516068`, rol `arn:aws:iam::677265516068:role/AlertaChaqueoSageMakerRole`). Prohibido: endpoints en tiempo real, GPU, >1 instancia de entrenamiento, NAT, balanceadores.

## Estado hecho
- BD local (Docker `alerta_chaqueo_db`, puerto 5434) con municipios, focos, clima, 1.680 predicciones de sept-2024. Migraciones 001 y 002 aplicadas.
- Modelos XGBoost (propagación e inicio) en `ml/`; dataset en `data/dataset/`; resultados en `ml/resultados.md`.
- Backend Django (CU-01/02): `GET /api/riesgo`, `/api/riesgo/fechas`, `/api/municipios`, `/api/municipios/{id}/riesgo`, `/health`. Contenedor `alerta_chaqueo_web` en localhost:8000 (reconstruir con `docker compose --profile backend build web` tras cambios). `make lint && make test` antes de dar algo por listo.
- SageMaker: endpoint serverless `alerta-chaqueo-riesgo` InService (con modelos entrenados en Docker local). Prueba: `ml\.venv\Scripts\python ml\sagemaker\probar.py`.

## RESUELTO: Processing job completado (actualización posterior)
`alerta-chaqueo-proc-20261212-233035` terminó bien, el modelo quedó en `s3://alerta-chaqueo-677265516068/modelos/alerta-chaqueo-proc-20261212-233035/model.tar.gz` y el endpoint se actualizó (modelo/config `alerta-chaqueo-riesgo-20261212-233035`), InService. `probar.py` OK: mismo tipo_riesgo en las 3 filas, diferencias de probabilidad vs local 0.009–0.024. **Falta solo** anotarlo en `docs/aws-recursos.md`. Lo de abajo en "En curso" sobre el job ya no aplica.

## Estado al 13/12 00:30 (revisado y verificado)
- Frontend Angular 21 hecho: mapa, detalle, perfil, replay "Ver septiembre 2024", focos, copiloto. `npm run build`, `npm test` (9 tests) y `npm run lint` pasan. Inicial 329 kB sin comprimir (79 kB transferidos).
- Backend: `/api/focos` y `/api/copiloto` existen; `ruff` y 30 tests pasan. **Falta** `POST /internal/import` (no es imprescindible para la demo: el replay se carga con `importar_replay`).
- Permisos AWS del perfil `alerta` verificados (solo lectura): Beanstalk, RDS, Amplify, Bedrock, SNS, SSM, Budgets, IAM, EC2, Polly responden OK.
- Falta: README raíz, despliegue (RDS, Beanstalk, Amplify), Bedrock real y guardrail, video. `pipeline/` está vacío.

## En curso (histórico)
- **Processing job** `alerta-chaqueo-proc-20261212-233035` (ml.t3.large), lanzado con `ml\.venv\Scripts\python ml\sagemaker\lanzar.py --fase procesar --confirmar` (proceso en segundo plano; si el proceso murió, el job sigue en AWS). Revisar con boto3 (`describe_processing_job`, perfil `alerta`). Si completó pero no se desplegó: empaquetar la salida y correr `lanzar.py --fase desplegar --modelo-s3 <uri model.tar.gz>`. Si falló, ver CloudWatch `/aws/sagemaker/ProcessingJobs`; causas probables: la imagen no tiene `bash`/`python3` o `pip` sin internet (en ese caso quitar el `pip install` y usar pyarrow ya incluido, o seguir con el modelo local, que ya está desplegado).
- Al terminar: correr `probar.py` y actualizar `docs/aws-recursos.md` (job, modelo/config nuevos, objetos S3). En la presentación decir la verdad: "entrenado con SageMaker Processing" (no Training Job, cuota en 0).
- Solicitud de cuota de entrenamiento (`L-611FA074`) y caso de soporte `179711749000371`: el usuario debe pegar a mano la justificación en Support Center. Opcional, si se aprueba: `lanzar.py --fase entrenar --confirmar`.

## Pendiente (orden)
1. **Frontend Angular (CU-01, CU-02, CU-06)**: no existe, `frontend/` solo tiene CLAUDE.md. Mapa MapLibre + OSM, panel de detalle, selector de perfil (localStorage), botón "Ver septiembre 2024", `proxy.conf.json` → `http://localhost:8000`, PWA, bundle <300 kB, accesibilidad.
2. Backend: `GET /api/focos?fecha=` (CU-06) y copiloto con Bedrock (CU-05, Nova Lite + Guardrails, SSE, límite 20/h, respaldo si falla; Bedrock siempre simulado en tests; nunca en GET del mapa).
3. Despliegue: Beanstalk t3.micro + RDS db.t4g.micro (PostGIS), Amplify reenviando `/api/*`; `POST /internal/import` con token.
4. README del repo (público), demo en línea, video ≤5 min.
5. Opcional: AWS Budget con alerta a USD 10 (revisar primero solo lectura); migración 003 para decimales en `v_factores_texto`; plantillas específicas para tipo "inicio"; actualizar `xgboost-combinado-v1` (`activo`, `endpoint_sagemaker`) al desplegar.

## Trampas conocidas
- Git Bash: `export MSYS_NO_PATHCONV=1` para rutas `/tmp` con docker; `python` no existe allí (usar `py` o `ml\.venv`). Bind mounts desde D: llegan vacíos en Docker; usar `docker cp`.
- Ruff: `scratchpad\ruffenv\Scripts\ruff` (hay 1 aviso E501 en `ml/sagemaker/lanzar.py`, inofensivo).
- Esquema: `db/alerta_chaqueo.sql` manda; cambios solo en `db/migrations/NNN_*.sql`. Diciembre es lluvias: la demo usa septiembre 2024.
