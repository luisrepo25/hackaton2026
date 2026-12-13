# Alerta Chaqueo: guía completa

Hackathon AWS de Código Facilito, **Reto 1: Copilotos inteligentes**. Estado al 13/12/2026.

## 1. Qué es, en una frase
Una web que dice **qué tan probable es que haya incendios (chaqueos) mañana en cada municipio de Santa Cruz, Bolivia**, y lo convierte en acciones claras ("No quemes hoy") según quién eres: productor rural, vecino de la ciudad u operador de emergencias.

El problema que resuelve es el que plantea el reto: una predicción es un número que casi nadie sabe interpretar. Aquí el número se convierte en una recomendación.

## 2. Cómo funciona, paso a paso
1. **Se juntan datos.** Focos de calor reales de la NASA (satélite VIIRS, 2018–2024) y clima diario de Open-Meteo (temperatura, humedad, viento, lluvia). Esto se hizo una vez, con los datos históricos.
2. **Se arma una tabla de entrenamiento.** Una fila por municipio y por día (56 municipios × 730 días, de 2023 a 2024), con variables como "focos de ayer", "focos de los últimos 7 días", "días sin lluvia", "temperatura máxima" y la tasa histórica de fuego.
3. **Se entrenan dos modelos XGBoost** (un tipo de IA para tablas):
   - **Propagación:** cuando ya hay fuego cerca, ¿se va a extender mañana? Es el más preciso (AUC 0,90).
   - **Inicio:** cuando no hay fuego cerca, ¿empezará uno? Es más difícil (AUC 0,77).
   El AUC mide qué tan bien separa los días con fuego de los días sin fuego (1 es perfecto, 0,5 es azar). Ambos le ganan a las reglas simples con las que los comparamos.
4. **Cada predicción trae su explicación.** Con SHAP se calcula qué variables pesaron más (por ejemplo "89 focos cerca hoy"), y eso se muestra en texto simple.
5. **La probabilidad se convierte en un nivel:** bajo, moderado, alto o extremo, con un color y un texto. Los umbrales los calcula la base de datos.
6. **Se guarda una recomendación por perfil** (productor, vecino, operador) para cada municipio y día.
7. **El usuario abre la web.** Ve el mapa coloreado por nivel, toca un municipio y aparece el detalle: nivel, probabilidad, los 3 factores principales, el clima y las acciones recomendadas para su perfil.
8. **Modo replay (septiembre 2024).** Como diciembre es época de lluvias y el mapa real sale casi todo en "bajo", la demo usa septiembre de 2024, mes de incendios fuertes. El botón "Ver septiembre 2024" permite recorrer los días y ver los focos reales encima para compararlos con lo que predijo el modelo.
9. **Copiloto.** El usuario escribe una pregunta ("¿Puedo quemar hoy?") y el sistema responde en streaming. El contexto sale solo de la base de datos. Usa Amazon Bedrock con un guardrail y, si Bedrock falla o hay demasiadas consultas, responde con la recomendación ya guardada.

## 3. Arquitectura desplegada (AWS, us-east-1)
```
Usuario ──https──> AWS Amplify (frontend Angular)
                       │  /api/*  (reenvío)
                       ▼
                  Amazon CloudFront (HTTPS, sin caché)
                       │  http
                       ▼
          AWS Elastic Beanstalk (Docker, t3.micro, Django)
              │                │                │
              ▼                ▼                ▼
        Amazon RDS       Amazon Bedrock    SageMaker (endpoint
     (PostgreSQL+PostGIS)  (copiloto)      serverless, modelo de riesgo)
```
- **Amplify** sirve la web. Reenvía `/api/*` a CloudFront, así el navegador siempre habla con un solo dominio.
- **CloudFront** existe solo porque Amplify exige destinos HTTPS y Beanstalk de una instancia solo habla HTTP.
- **Beanstalk** corre Django en un contenedor Docker (se eligió Docker y no la plataforma Python porque GeoDjango necesita las librerías GDAL, que Amazon Linux no trae; ver `docs/decisiones.md`).
- **RDS** guarda municipios, predicciones, recomendaciones, clima y los focos de septiembre 2024. No tiene acceso público.
- **SageMaker** tiene el endpoint serverless `alerta-chaqueo-riesgo` con los modelos entrenados.
- **Bedrock** (Amazon Nova Lite con Guardrails) genera las respuestas del copiloto.
- **Lambda + EventBridge Scheduler** ejecutan todos los días a las 06:00 (La Paz) `alerta-chaqueo-pronostico`: lee `entradas/AAAA-MM-DD.json` de S3, invoca el endpoint de SageMaker y guarda `pronosticos/AAAA-MM-DD.json`.
- **Amazon Polly** convierte la recomendación en audio (voz Lupe, es-US, neural). El backend lo pide a Polly y lo guarda en caché una hora; el permiso está en el rol de la instancia de Beanstalk.

### Direcciones
| Qué | Dirección |
| --- | --- |
| Demo (frontend) | https://main.dl2kbt21wcl6u.amplifyapp.com |
| Backend por CloudFront | https://d1f1wijgwi4cct.cloudfront.net |
| Backend directo | http://alerta-chaqueo-api.eba-wfptphre.us-east-1.elasticbeanstalk.com |

## 4. Dónde está cada cosa (carpeta `d:\hackaton\Sistema`)
| Carpeta o archivo | Qué contiene |
| --- | --- |
| `CLAUDE.md` (raíz, `backend/`, `frontend/`) | Reglas del proyecto para los agentes: casos de uso, estilo, prohibiciones |
| `db/alerta_chaqueo.sql` | Esquema base de la base de datos (manda sobre todo lo demás) |
| `db/migrations/001_tipo_riesgo.sql`, `002_variables_modelo.sql` | Cambios al esquema: tipo de riesgo (propagación/inicio) y variables nuevas del modelo |
| `db/carga/` | Scripts que cargaron municipios y focos (`preparar_limites.py`, `cargar_datos.sql`) |
| `data/` | Datos pesados (FIRMS, límites, clima, dataset). **No se sube a git.** `data/README.md` explica cada carpeta |
| `data/despliegue/` | `demo.sql.gz` (volcado de la base para la nube) y `backend.zip` (paquete de Beanstalk). No se sube a git |
| `ml/preparar_dataset.py` | Arma la tabla de entrenamiento |
| `ml/entrenar_local.py` | Entrena los dos modelos en tu PC y los compara con reglas simples |
| `ml/inferencia.py` | Calcula predicciones y factores SHAP |
| `ml/resultados.md` | Métricas finales |
| `ml/sagemaker/train.py`, `inference.py` | Código que corre dentro de SageMaker |
| `ml/sagemaker/lanzar.py` | Lanza el entrenamiento (Processing job) y despliega el endpoint. Sin `--confirmar` solo muestra el plan |
| `ml/sagemaker/probar.py` | Compara el endpoint en la nube contra el cálculo local |
| `backend/` | Django + DRF. `apps/riesgo` (mapa y detalle), `apps/territorio` (municipios y focos), `apps/copiloto` (chat), `apps/alertas` (modelos de SMS, sin lógica aún) |
| `backend/Dockerfile` y `Dockerfile.prod`, `entrypoint.sh` | Imagen local y de producción. El arranque carga los datos en RDS la primera vez |
| `backend/tests/` | 30 tests (mapa, focos, copiloto) |
| `frontend/` | Angular 21: mapa (`features/mapa`), detalle (`features/municipio`), copiloto (`features/copiloto`), perfil, leyenda |
| `pipeline/crear_rds.py` | Crea grupos de seguridad y la base RDS |
| `pipeline/crear_beanstalk.py` | Crea roles de IAM y el entorno de Beanstalk |
| `pipeline/crear_cloudfront.py` | Crea la distribución de CloudFront |
| `pipeline/desplegar_amplify.py` | Publica el frontend en Amplify |
| `pipeline/empaquetar_backend.py` | Arma `backend.zip` |
| `docs/aws-recursos.md` | Lista de todo lo creado en AWS y cómo borrarlo |
| `docs/decisiones.md` | Decisiones técnicas y su razón |
| `docs/traspaso.md` | Notas para pasar el trabajo a otro agente |
| `docs/guia-completa.md` | Este documento |

## 5. Qué se hizo, en orden
1. **Revisión y base:** se ordenó el monorepo, se creó Docker con PostgreSQL+PostGIS local (puerto 5434), y se cargaron los 56 municipios de Santa Cruz y 1,77 millones de focos de calor.
2. **Datos y modelo:** clima de Open-Meteo, dataset, dos modelos XGBoost, comparación contra reglas simples, explicaciones SHAP.
3. **Backend (CU-01, CU-02):** API del mapa y del detalle, compresión gzip (el mapa baja de 126 kB a 31 kB), predicciones de septiembre 2024 cargadas.
4. **SageMaker (CU-07):** el entrenamiento normal (Training Job) quedó bloqueado porque la cuenta nueva tiene cuota 0. Se pidió un aumento (caso de soporte 179711749000371, sin resolver). Como alternativa se usó un **Processing job** (`alerta-chaqueo-proc-20261212-233035`, ml.t3.large, unos 2 minutos) con el mismo código, y se actualizó el endpoint serverless con ese modelo. La prueba da el mismo nivel de riesgo que el cálculo local, con diferencias de probabilidad de 0,01 a 0,02.
5. **Frontend (CU-01, CU-02, CU-06):** mapa MapLibre sobre OpenStreetMap, panel de detalle, selector de perfil, replay de septiembre 2024, capa de focos, copiloto.
6. **Backend (CU-05, CU-06):** `/api/focos` y `/api/copiloto` (streaming).
7. **Despliegue:** RDS, Beanstalk, CloudFront y Amplify. Se corrigió un error de importación de MapLibre que dejaba el mapa en blanco en producción.

## 6. Casos de uso: qué está listo
| CU | Qué | Estado |
| --- | --- | --- |
| 01 | Mapa de riesgo | Hecho |
| 02 | Detalle y recomendación | Hecho |
| 03 | Pronóstico diario automático | **Parcial**: Lambda + EventBridge invocan SageMaker y guardan en S3, con variables de septiembre 2024. No descarga datos nuevos ni se importa a la base |
| 04 | Recomendaciones por perfil | Hecho (plantillas) |
| 05 | Copiloto | Hecho, pero con la respuesta de respaldo mientras Bedrock esté sin cuota |
| 06 | Replay septiembre 2024 | Hecho |
| 07 | Entrenar y desplegar el modelo | Hecho con Processing job |
| 12 | Audio con Amazon Polly (botón "Escuchar") | Hecho |
| 08–11, 13 | SMS, alertas, ranking, humo, administración | No hechos |

## 7. Problemas conocidos (decirlos con honestidad en la presentación)
- **El modelo se entrenó con un Processing job, no con un Training Job**, porque la cuota de entrenamiento de la cuenta nueva es 0. Sigue siendo SageMaker.
- **Bedrock tiene la cuota diaria de tokens agotada** (`ThrottlingException`). El copiloto responde con la recomendación guardada (`origen: "respaldo"`). Para texto generado hay que pedir un aumento de cuota o esperar al reinicio.
- **El endpoint de SageMaker no se usa en vivo en la web.** La web lee las predicciones ya guardadas en la base. El endpoint está desplegado y probado, pero el pronóstico diario que lo llamaría (CU-03) no existe aún.
- **Los datos son de septiembre 2024**, no de hoy. Es a propósito (diciembre es lluvia).
- **Los municipios coloreados no se confirmaron en una captura automática.** Tras corregir el mapa, recargar con Ctrl + Shift + R y verificar a mano.
- **Sin commits ni repositorio en GitHub todavía.** Es un entregable obligatorio.

## 8. Qué falta para entregar (en orden)
1. Verificar el mapa a mano (Ctrl + Shift + R) y probar el flujo completo: mapa → "Ver septiembre 2024" → tocar San Ignacio → cambiar de perfil → preguntar al copiloto.
2. **README** del repositorio con diagrama de arquitectura.
3. **Repositorio público en GitHub** (hacer commit; no incluir `data/`, `.env` ni claves).
4. **Video de 5 minutos como máximo** (si pasa, descalifican). Guion sugerido: 0:00 problema, 0:30 arquitectura, 1:30 demo del mapa y replay, 3:00 copiloto, 4:00 servicios AWS usados y cierre.
5. Pedir aumento de cuota de Bedrock y, si hay tiempo, la de entrenamiento de SageMaker.

## 9. Costos y cómo borrar todo
Todo usa los créditos gratuitos. Hay un Budget `alerta-chaqueo-10usd` con alerta. Lo que genera costo continuo es la base RDS, la instancia de Beanstalk y CloudFront. **Al terminar la hackathon, borra:**
1. Entorno y aplicación de Beanstalk.
2. Base RDS `alerta-chaqueo-bd` (sin snapshot final).
3. Distribución de CloudFront (primero deshabilítala).
4. App de Amplify.
5. Endpoint `alerta-chaqueo-riesgo` de SageMaker (serverless, sin costo cuando está inactivo, pero conviene borrarlo).
6. Grupos de seguridad, grupo de subredes, parámetros SSM `/alerta-chaqueo/*` y los roles de IAM de Beanstalk.
El detalle está en `docs/aws-recursos.md`.

## 10. Comandos útiles
```
docker compose up -d db                                   # base de datos local
docker compose --profile backend up -d web                # backend local (localhost:8000)
cd frontend && npm start                                   # frontend local (usa proxy a :8000)
cd frontend && npm run lint && npm test && npm run build   # verificar el frontend
ml\.venv\Scripts\python ml\sagemaker\probar.py             # probar el endpoint de SageMaker
```
Para volver a publicar el frontend: `npm run build` en `frontend/` y luego `ml\.venv\Scripts\python pipeline\desplegar_amplify.py`.
