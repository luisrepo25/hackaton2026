# Alerta Chaqueo

Copiloto que predice el riesgo de incendio (chaqueo) de mañana por municipio de Santa Cruz, Bolivia, y lo convierte en acciones claras para productores rurales, vecinos de la ciudad y operadores de emergencia. Proyecto para la hackathon AWS de Código Facilito, **Reto 1: Copilotos inteligentes** (modelo en Amazon SageMaker + recomendaciones con Amazon Bedrock).

## Criterios de evaluación (guían cada decisión)
- Uso de servicios AWS 35 %, Impacto 25 %, Innovación 25 %, Software funcional 15 %.
- Entregables obligatorios: repo público en GitHub con README, demo web en línea y video de 5 minutos como máximo (si se pasa, quedamos descalificados).
- Prioriza que la demo funcione de punta a punta antes que agregar funciones nuevas.

## Estructura del monorepo
```
backend/    Django + DRF (API, copiloto en vivo, suscripciones, admin)   -> ver backend/CLAUDE.md
frontend/   Angular PWA (mapa, detalle, copiloto, replay)               -> ver frontend/CLAUDE.md
pipeline/   Lambdas en Python + definición de Step Functions (pronóstico diario)
ml/         Notebooks y scripts de entrenamiento de SageMaker (XGBoost)
db/         alerta_chaqueo.sql (esquema base) y db/migrations/NNN_*.sql
docs/       Casos de uso y decisiones
```

## Arquitectura (us-east-1)
- **Frontend:** Angular en AWS Amplify Hosting. Amplify reenvía `/api/*` a Django (sin CORS ni contenido mixto).
- **Backend:** Django en AWS Elastic Beanstalk (plataforma Python, una instancia t3.micro, sin balanceador).
- **BD:** Amazon RDS for PostgreSQL con PostGIS. Sin acceso público; solo acepta conexiones desde el security group de Beanstalk.
- **Pipeline diario (06:00 hora Bolivia):** EventBridge Scheduler → Step Functions → Lambdas (NASA FIRMS, Open-Meteo, variables) → endpoint serverless de SageMaker → Bedrock (Amazon Nova Lite + Guardrails, cubierto por los créditos) → S3 → `POST /internal/import` en Django → RDS.
- **Mensajes:** Amazon SNS (SMS, solo envío con Sender ID en Bolivia) y Amazon Polly (audio).
- **Operación:** CloudWatch, SSM Parameter Store / Secrets Manager, AWS Budgets.

## Casos de uso (IDs que se usan en commits, PRs y tests)
Must (MVP): CU-01 mapa de riesgo · CU-02 detalle y recomendación · CU-03 pronóstico diario · CU-04 recomendaciones por perfil · CU-05 copiloto · CU-06 replay histórico (septiembre 2024) · CU-07 entrenar y desplegar modelo.
Should: CU-08 suscripción SMS · CU-09 alerta de riesgo alto · CU-10 ranking para brigadas.
Could: CU-11 humo y salud · CU-12 audio con Polly · CU-13 administración.
No hacer: app móvil nativa, SMS de ida y vuelta, bot de WhatsApp, reportes con fotos.

## Reglas para el agente
- Antes de programar, di qué caso de uso (CU-XX) atiendes. Si no encaja en ninguno, pregunta.
- El esquema de la BD manda: `db/alerta_chaqueo.sql`. No inventes tablas ni columnas. Un cambio de esquema va en un archivo nuevo `db/migrations/NNN_descripcion.sql` y se refleja en los modelos.
- Nunca subas secretos (claves de FIRMS, credenciales de BD, tokens). Van en variables de entorno, SSM o Secrets Manager. `.env` está en `.gitignore`; mantén `.env.example` al día.
- Nada de llaves de acceso de AWS en el código: usa roles de IAM (instancia de Beanstalk, rol de Lambda).
- Textos para usuarios en español de Bolivia, claros y cortos, sin tecnicismos. Código e identificadores del dominio en español, igual que la BD (`municipio`, `prediccion_riesgo`).
- Fechas: en BD, `date` para días y `timestamptz` para instantes. La zona del negocio es `America/La_Paz`.
- Diciembre es época de lluvias y el mapa real sale casi todo en "bajo". Para la demo se usa CU-06 con fechas de septiembre de 2024.
- Commits pequeños en formato Conventional Commits con el CU: `feat(CU-05): streaming de respuestas del copiloto`.
- La cuenta usa solo los créditos gratuitos de cuenta nueva (USD 100 a 200). Usa lo más chico: EC2 t3.micro, RDS db.t4g.micro, SageMaker serverless. Prohibido sin acuerdo: NAT Gateway, balanceadores de carga, instancias grandes, endpoints de SageMaker en tiempo real y modelos de Bedrock de AWS Marketplace.

## Comandos rápidos
```
docker compose up -d db                         # PostGIS local (postgis/postgis)
psql "$DATABASE_URL" -f db/alerta_chaqueo.sql   # crear esquema en una BD vacía
cd backend && make dev                          # ver backend/CLAUDE.md
cd frontend && npm start                        # ver frontend/CLAUDE.md
```
