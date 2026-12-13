# Recursos de AWS

Cuenta `677265516068`, región `us-east-1`, perfil de CLI/boto3 `alerta`. Sin claves en el repo.
Los topes de gasto (una instancia de entrenamiento, endpoint serverless, sin GPU ni endpoints en tiempo real)
están fijos en `ml/sagemaker/lanzar.py`.

## Ya existían (no los creó el proyecto desde código)
| Recurso | Nombre |
|---|---|
| Bucket S3 | `alerta-chaqueo-677265516068` (prefijos `dataset/`, `diario/`, `modelos/`, `raw/clima/`, `raw/firms/historico/`) |
| Rol IAM de SageMaker | `arn:aws:iam::677265516068:role/AlertaChaqueoSageMakerRole` |

## Creados por el proyecto (2026-12-12)
| Recurso | Nombre / ruta | Detalle |
|---|---|---|
| Objeto S3 | `s3://alerta-chaqueo-677265516068/dataset/dataset.parquet` | 502.386 bytes, 40.880 filas |
| Objeto S3 | `s3://.../codigo/alerta-chaqueo-train-20261212-231149/sourcedir.tar.gz` | 1.647 bytes. Sobró de un intento de entrenamiento que AWS rechazó por cuota; sin uso. |
| Objeto S3 | `s3://.../codigo/alerta-chaqueo-proc-20261212-233035/train.py` | 3.136 bytes. Script ejecutado por el Processing job. |
| Objeto S3 | `s3://.../modelos/local-20261212-231811/model.tar.gz` | 232.887 bytes. `propagacion.json`, `inicio.json` y `meta.json` entrenados **fuera de SageMaker** (contenedor Docker local con xgboost 1.7.6); primer respaldo del endpoint. |
| Objeto S3 | `s3://.../modelos/despliegue-20261212-231811/model.tar.gz` | 234.945 bytes. Paquete del primer despliegue (local). |
| Processing job | `alerta-chaqueo-proc-20261212-233035` | `ml.t3.large` x1 (`sagemaker-xgboost:1.7-1`), `Completed` (~2 min). |
| Objeto S3 | `s3://.../modelos/alerta-chaqueo-proc-20261212-233035/salida/` | `inicio.json` (394.189 B), `propagacion.json` (495.157 B) y `meta.json` (763 B) generados por el Processing job. |
| Objeto S3 | `s3://.../modelos/alerta-chaqueo-proc-20261212-233035/model.tar.gz` | 232.660 bytes. Artefacto empaquetado desde la salida del Processing job. |
| Objeto S3 | `s3://.../modelos/despliegue-20261212-233035/model.tar.gz` | 234.670 bytes. Lo mismo más `code/inference.py`; es lo que lee actualmente el endpoint. |
| Modelo SageMaker | `alerta-chaqueo-riesgo-20261212-233035` | Imagen `sagemaker-xgboost:1.7-1`, script `inference.py` (reemplazó a `...-231811`). |
| Configuración de endpoint | `alerta-chaqueo-riesgo-20261212-233035` | Serverless: 2048 MB, concurrencia máxima 1, sin instancias (reemplazó a `...-231811`). |
| **Endpoint** | **`alerta-chaqueo-riesgo`** | **Serverless, estado `InService`.** Un solo endpoint con los dos modelos (propagación e inicio), actualizado con `alerta-chaqueo-riesgo-20261212-233035`. |
| Solicitud de cuota | `c20061464235420485ff9a0add940b3cpZ5XPldW` | Ver «Cuota de entrenamiento». |

No hay training jobs: `list_training_jobs` devuelve vacío. El entrenamiento en la nube se realizó mediante SageMaker Processing (`alerta-chaqueo-proc-20261212-233035`).

## Cuota de entrenamiento (pendiente)
`CreateTrainingJob` falló con `ResourceLimitExceeded`: la cuota «ml.m5.large for training job usage»
(`L-611FA074`) es 0. Todas las cuotas de entrenamiento de SageMaker de la cuenta están en 0 (m5.large, m5.xlarge,
c5.xlarge, m4.xlarge, t3.*; normales y spot), todas ajustables en Service Quotas. La cuota de endpoints serverless
sí estaba disponible (5 endpoints, concurrencia total 10).

- Se pidió 1 instancia para `ml.m5.large`. Estado: `CASE_OPENED`, caso de soporte `179711749000371`.
- La justificación («proyecto de hackathon, 1 instancia, jobs de entrenamiento cortos, menos de 15 minutos») hay que
  pegarla a mano en el caso, desde el Support Center de la consola: la API de Service Quotas no tiene campo de
  justificación y el plan de la cuenta no permite la API de Support.
- Cuando se apruebe: `ml\.venv\Scripts\python ml\sagemaker\lanzar.py --fase entrenar --confirmar` y luego
  `--fase desplegar --modelo-s3 <salida del job> --confirmar` para cambiar el modelo del endpoint.

## Prueba del endpoint
`ml/sagemaker/probar.py`, 3 filas del 14 de septiembre de 2024: coincide el `tipo_riesgo` en las tres; la
probabilidad difiere entre 0,009 y 0,024 respecto a la inferencia local, porque los modelos de la nube se
entrenaron con xgboost 1.7.6 y los locales con 3.x.

## Cómo borrar todo lo que cree el proyecto
`delete_endpoint('alerta-chaqueo-riesgo')`, `delete_endpoint_config` y `delete_model` con los nombres de arriba, y
borrar los objetos S3 de la tabla. Un endpoint serverless no cobra si no recibe llamadas, pero conviene borrarlo
al terminar la hackathon.

## Despliegue (13/12/2026)
| Recurso | Nombre | Notas |
| --- | --- | --- |
| Grupos de seguridad | `alerta-chaqueo-web` (80 desde internet), `alerta-chaqueo-bd` (5432 solo desde el grupo web) | VPC por defecto |
| Grupo de subredes | `alerta-chaqueo-subredes` | |
| RDS | `alerta-chaqueo-bd` | PostgreSQL 16.16 db.t4g.micro, 20 GB, privada, sin protección de borrado |
| SSM SecureString | `/alerta-chaqueo/db-password`, `/alerta-chaqueo/secret-key` | claves generadas al azar |
| IAM | `aws-elasticbeanstalk-ec2-role` (+ perfil), `aws-elasticbeanstalk-service-role` | |
| Beanstalk | app `alerta-chaqueo`, entorno `alerta-chaqueo-api` | Docker, SingleInstance, t3.micro |
| Budget | `alerta-chaqueo-10usd` | ya existía |

Para borrar al terminar: terminar el entorno y la app de Beanstalk, borrar la RDS (sin snapshot final), los dos grupos de seguridad, el grupo de subredes, los parámetros SSM y los roles.
| CloudFront | `EF1CRLJ60XGFD` (`d1f1wijgwi4cct.cloudfront.net`) | HTTPS delante de Beanstalk, sin caché, PriceClass_100. Necesario porque Amplify solo acepta destinos HTTPS |
| Amplify | app `alerta-chaqueo`, rama `main`, https://main.dl2kbt21wcl6u.amplifyapp.com | Subida manual (`pipeline/desplegar_amplify.py`); `/api/*` → CloudFront |
| URL backend | http://alerta-chaqueo-api.eba-wfptphre.us-east-1.elasticbeanstalk.com | |
| SageMaker | Processing job `alerta-chaqueo-proc-20261212-233035`; modelo/config `alerta-chaqueo-riesgo-20261212-233035`; endpoint `alerta-chaqueo-riesgo` | |
Borrar también: la distribución de CloudFront (primero deshabilitarla) y la app de Amplify.
| Polly | voz `Lupe` (es-US, neural) | Sin recursos que borrar. Lo invoca el backend con el rol de Beanstalk (`polly:SynthesizeSpeech`). `GET /api/municipios/{id}/audio` |
| Lambda | `alerta-chaqueo-pronostico` (Python 3.12, 256 MB) | código en `pipeline/lambda_pronostico/handler.py` |
| EventBridge Scheduler | `alerta-chaqueo-diario` | cron(0 6 * * ? *) America/La_Paz |
| IAM | `alerta-chaqueo-lambda-rol`, `alerta-chaqueo-scheduler-rol` | |
| S3 | `entradas/` (30 archivos) y `pronosticos/` | variables de entrada y resultados del pronóstico |
Borrar también: el programa del Scheduler, la Lambda, sus dos roles y los prefijos `entradas/` y `pronosticos/`.
