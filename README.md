# 🔥 Alerta Chaqueo

**Un copiloto que dice qué tan probable es que haya incendios mañana en cada municipio de Santa Cruz, Bolivia, y lo convierte en acciones claras para cada persona.**

Proyecto para la **Hackathon AWS desde Cero (Código Facilito, diciembre 2026)** · **Reto 1: Copilotos inteligentes**.

| | |
| --- | --- |
| 🌐 **Demo en línea** | https://main.dl2kbt21wcl6u.amplifyapp.com |
| 🎬 **Video (máx. 5 min)** | _pendiente: agregar enlace_ |
| 📚 **Guía completa** | [docs/guia-completa.md](docs/guia-completa.md) |

> **Para probar la demo:** abre el enlace, pulsa **"Ver septiembre 2024"**, toca **San Ignacio**, cambia de perfil y pregúntale algo al copiloto. Usamos septiembre de 2024 porque en diciembre es época de lluvias y el mapa real sale casi todo en "bajo".

## El problema
Cada año los chaqueos (quemas) en Santa Cruz se salen de control. Las predicciones de riesgo suelen ser un número o un mapa técnico que casi nadie sabe interpretar: un productor no sabe si **puede quemar hoy**, un vecino no sabe si **debe cerrar las ventanas**, y una brigada no sabe **adónde ir primero**.

## La solución
Alerta Chaqueo toma una predicción y la convierte en una recomendación que cualquiera puede poner en práctica:

- 🗺️ **Mapa de riesgo** por municipio, con 4 niveles (bajo, moderado, alto, extremo). El nivel siempre va con texto, no solo con color.
- 💡 **Explicación simple:** los 3 factores que más pesaron (por ejemplo "89 focos cerca hoy").
- 👥 **Recomendaciones por perfil:** productor rural, vecino urbano y operador de emergencias.
- 🤖 **Copiloto** que responde preguntas como "¿Puedo quemar hoy?", basándose solo en los datos del municipio y citando la fecha.
- ⏪ **Replay de septiembre 2024:** recorre día por día lo que predijo el modelo y compáralo con los focos de calor reales.

## Cómo funciona
1. Se juntan **focos de calor reales** de la NASA (satélite VIIRS) y **clima diario** de Open-Meteo.
2. Con eso se arma una tabla de 56 municipios × 730 días y se entrenan **dos modelos XGBoost**:
   - **Propagación:** si ya hay fuego cerca, ¿se extiende mañana?
   - **Inicio:** si no hay fuego cerca, ¿empezará uno?
3. Cada predicción trae su **explicación con SHAP**, que se traduce a texto simple.
4. La probabilidad se convierte en un **nivel de riesgo** y en **acciones por perfil**.
5. La web muestra el mapa; al tocar un municipio abre el detalle y el copiloto.

### Resultados del modelo (datos de prueba: julio–diciembre 2024)
| Modelo | AUC | Comparación contra una regla simple |
| --- | --- | --- |
| Propagación | **0,90** | Regla "hubo fuego hoy": 0,82 |
| Inicio de fuego | **0,77** | Regla "más de 10 días sin lluvia": 0,56 |

El AUC mide qué tan bien se separan los días con fuego de los días sin fuego (1 es perfecto, 0,5 es azar). Detalle en [ml/resultados.md](ml/resultados.md).

## Arquitectura (AWS, us-east-1)
```mermaid
flowchart LR
    U[Usuario] -->|HTTPS| A[AWS Amplify<br/>Frontend Angular]
    A -->|/api/*| C[Amazon CloudFront<br/>HTTPS]
    C -->|HTTP| B[AWS Elastic Beanstalk<br/>Django en Docker, t3.micro]
    B --> R[(Amazon RDS<br/>PostgreSQL + PostGIS)]
    B -->|copiloto| BR[Amazon Bedrock<br/>Nova Lite + Guardrails]
    S3[(Amazon S3<br/>datos y modelos)] --> SM[Amazon SageMaker<br/>entrenamiento y endpoint serverless]
    SM -.predicciones guardadas.-> R
```

### Cómo usamos los servicios de AWS
| Servicio | Para qué |
| --- | --- |
| **Amazon SageMaker** | Entrena los modelos de riesgo (Processing job) y los sirve en un **endpoint serverless** (`alerta-chaqueo-riesgo`), sin instancias encendidas. |
| **Amazon Bedrock** | El copiloto genera respuestas en español simple con **Amazon Nova Lite** y **Guardrails**. Si Bedrock falla, responde con la recomendación guardada. |
| **Amazon RDS** (PostgreSQL + PostGIS) | Municipios, predicciones, recomendaciones, clima y focos. Privada, sin acceso público. |
| **AWS Elastic Beanstalk** (Docker) | Ejecuta el backend Django en una instancia `t3.micro`, sin balanceador. |
| **AWS Amplify** | Publica la web y reenvía `/api/*` al backend. |
| **Amazon CloudFront** | Da HTTPS delante del backend, porque Amplify solo reenvía a destinos HTTPS. |
| **AWS Lambda + Amazon EventBridge Scheduler** | Cada día a las 06:00 (hora de Bolivia) una Lambda invoca el endpoint de SageMaker con las variables del día y guarda el pronóstico en S3. |
| **Amazon Polly** | Lee en voz alta la recomendación (botón "Escuchar"), voz Lupe en español, para quien lee poco o está en el campo. |
| **Amazon S3** | Dataset de entrenamiento, código y modelos. |
| **AWS Systems Manager (SSM)** | Guarda las claves; no hay secretos en el código. |
| **AWS IAM, Budgets, EC2** | Roles de mínimo permiso, alerta de gasto y cómputo de Beanstalk. |

Todo está dimensionado para los créditos gratuitos: `t3.micro`, `db.t4g.micro`, SageMaker serverless. Sin NAT Gateway, sin balanceadores y sin endpoints en tiempo real.

## Casos de uso
| CU | Qué | Estado |
| --- | --- | --- |
| 01 | Mapa de riesgo | ✅ |
| 02 | Detalle y recomendación | ✅ |
| 04 | Recomendaciones por perfil | ✅ |
| 05 | Copiloto con Bedrock | ✅ (con respaldo, ver límites) |
| 06 | Replay de septiembre 2024 | ✅ |
| 07 | Entrenar y desplegar el modelo | ✅ |
| 12 | Audio de la recomendación con Amazon Polly (botón "Escuchar") | ✅ |
| 03 | Pronóstico diario: Lambda + EventBridge llaman al endpoint de SageMaker y guardan en S3 | 🟡 parcial (la web aún no lo lee ni descarga datos nuevos) |
| 08–11, 13 | SMS, alertas, ranking de brigadas, humo, administración | 🔜 |

## Límites actuales (con honestidad)
- **Datos de septiembre 2024.** El pronóstico diario (EventBridge → Lambda → SageMaker → S3) corre, pero con variables ya preparadas de septiembre 2024: no descarga focos ni clima nuevos, y la web todavía lee los datos guardados en la base y no el resultado de la Lambda.
- **El modelo se entrenó con un SageMaker Processing job** y no con un Training Job, porque la cuota de entrenamiento de una cuenta nueva es 0 (solicitud de aumento en curso).
- **Cuota de Bedrock:** en cuentas nuevas Bedrock limita los tokens por día. Cuando se agota, el copiloto responde con la recomendación guardada del día (`origen: "respaldo"`) en lugar de texto generado.
- La importación del pronóstico de S3 a la base (`POST /internal/import`) no está construida.

## Tecnologías
**Modelo:** Python, XGBoost, SHAP, pandas · **Backend:** Django 5, Django REST Framework, GeoDjango, gunicorn · **Base de datos:** PostgreSQL 16 + PostGIS · **Frontend:** Angular 21 (standalone, signals), MapLibre GL JS, Angular Material, PWA · **Datos:** NASA FIRMS (VIIRS), Open-Meteo, límites municipales de HDX.

## Estructura del repositorio
```
backend/    Django + DRF: API del mapa, detalle, focos y copiloto
frontend/   Angular PWA: mapa, detalle, copiloto, replay
ml/         Preparación de datos, entrenamiento, inferencia y código de SageMaker
db/         Esquema (alerta_chaqueo.sql), migraciones y carga de datos
pipeline/   Scripts de despliegue en AWS (RDS, Beanstalk, CloudFront, Amplify)
docs/       Guía completa, decisiones técnicas y recursos de AWS
data/       Datos pesados (no se versionan; ver data/README.md)
```

## Cómo correrlo en tu computadora
Requisitos: Docker, Node.js 22+ y Python 3.12.

```bash
# 1. Base de datos con PostGIS (puerto 5434)
docker compose up -d db

# 2. Backend (http://localhost:8000)
docker compose --profile backend up -d web

# 3. Frontend (http://localhost:4200, con proxy a /api)
cd frontend
npm ci
npm start
```
Los datos de septiembre 2024 deben estar cargados en la base local (ver [data/README.md](data/README.md) y `db/carga/`). Sin ellos, el mapa abre vacío.

**Pruebas y calidad**
```bash
docker compose --profile backend run --rm web sh -c "ruff check . && pytest -q"   # backend: 30 tests
cd frontend && npm run lint && npm test && npm run build                         # frontend
```

## Despliegue
Los scripts de [pipeline/](pipeline/) crean la infraestructura con el perfil de AWS configurado. Cada uno muestra primero el plan y solo crea recursos con `--confirmar`. El detalle de cada recurso y cómo borrarlo está en [docs/aws-recursos.md](docs/aws-recursos.md), y las decisiones técnicas en [docs/decisiones.md](docs/decisiones.md).

## Equipo
- Luis Fernando Blanco Bautista
- Brayan Rojas Irusta

## Fuentes de datos
- Focos de calor: NASA FIRMS (VIIRS NOAA-20).
- Clima: Open-Meteo (archivo histórico).
- Límites municipales: Humanitarian Data Exchange (HDX).
