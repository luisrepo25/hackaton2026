# Recursos de AWS

Región `us-east-1`. Todo se crea con scripts de [pipeline/](../pipeline) y [ml/sagemaker/](../ml/sagemaker), que primero muestran el plan y solo crean con `--confirmar`. No hay claves en el repositorio: las credenciales van por perfil de AWS y los secretos en SSM.

Los topes de gasto (una instancia de entrenamiento, endpoint serverless, sin GPU ni endpoints en tiempo real) están fijos en `ml/sagemaker/lanzar.py`.

## Modelo (SageMaker y S3)
| Recurso | Nombre | Detalle |
| --- | --- | --- |
| Bucket S3 | `alerta-chaqueo-*` | Prefijos `dataset/`, `codigo/`, `modelos/`, `entradas/`, `pronosticos/` |
| Dataset | `dataset/dataset.parquet` | 40.880 filas (56 municipios × 730 días) |
| Processing job | `alerta-chaqueo-proc-20261212-233035` | `ml.t3.large` ×1, imagen `sagemaker-xgboost:1.7-1`, completado en unos 2 minutos. Entrena los dos modelos (propagación e inicio) |
| Modelo | `alerta-chaqueo-riesgo-20261212-233035` | Script `inference.py` |
| Configuración de endpoint | `alerta-chaqueo-riesgo-20261212-233035` | Serverless: 2048 MB, concurrencia máxima 1, sin instancias |
| **Endpoint** | **`alerta-chaqueo-riesgo`** | **Serverless, `InService`.** Un solo endpoint con los dos modelos |

**Entrenamiento con Processing job.** `CreateTrainingJob` devuelve `ResourceLimitExceeded` en una cuenta nueva: todas las cuotas de entrenamiento de SageMaker están en 0 y AWS rechazó el aumento por falta de historial de facturación. Por eso entrenamos con un Processing job, que usa el mismo código y la misma imagen de SageMaker. Si se aprueba la cuota, el entrenamiento normal se lanza con `ml/sagemaker/lanzar.py --fase entrenar`.

**Prueba del endpoint.** `ml/sagemaker/probar.py` envía 3 filas del 14 de septiembre de 2024: el `tipo_riesgo` coincide en las tres y la probabilidad difiere entre 0,009 y 0,024 respecto del cálculo local, porque los modelos de la nube usan xgboost 1.7.6 y los locales 3.x.

## Backend, base de datos y web
| Recurso | Nombre | Notas |
| --- | --- | --- |
| Grupos de seguridad | `alerta-chaqueo-web` (80 desde internet), `alerta-chaqueo-bd` (5432 solo desde el grupo web) | VPC por defecto |
| Grupo de subredes | `alerta-chaqueo-subredes` | |
| RDS | `alerta-chaqueo-bd` | PostgreSQL 16.16 `db.t4g.micro`, 20 GB, privada, sin acceso público |
| SSM SecureString | `/alerta-chaqueo/db-password`, `/alerta-chaqueo/secret-key` | Claves generadas al azar |
| IAM | `aws-elasticbeanstalk-ec2-role` (con su perfil), `aws-elasticbeanstalk-service-role` | El rol de la instancia da acceso a Bedrock, Polly, SNS, SSM y S3 |
| Beanstalk | app `alerta-chaqueo`, entorno `alerta-chaqueo-api` | Docker, una instancia `t3.micro`, sin balanceador |
| CloudFront | `d1f1wijgwi4cct.cloudfront.net` | HTTPS delante de Beanstalk, sin caché. Amplify solo acepta destinos HTTPS |
| Amplify | app `alerta-chaqueo`, rama `main` | https://main.dl2kbt21wcl6u.amplifyapp.com. Reenvía `/api/*` a CloudFront |
| Budget | `alerta-chaqueo-10usd` | Alerta de gasto |

## Pronóstico diario y audio
| Recurso | Nombre | Notas |
| --- | --- | --- |
| Lambda | `alerta-chaqueo-pronostico` | Python 3.12, 256 MB. Código en `pipeline/lambda_pronostico/handler.py` |
| EventBridge Scheduler | `alerta-chaqueo-diario` | `cron(0 6 * * ? *)`, zona America/La_Paz |
| IAM | `alerta-chaqueo-lambda-rol`, `alerta-chaqueo-scheduler-rol` | Mínimo permiso |
| S3 | `entradas/` y `pronosticos/` | Variables de entrada y resultado del pronóstico |
| Amazon Polly | Voz `Lupe` (es-US, neural) | Sin recursos que crear. El backend lo invoca con el rol de Beanstalk: `GET /api/municipios/{id}/audio` |

## Cómo borrar todo al terminar la hackathon
1. Entorno y aplicación de Beanstalk.
2. Base RDS `alerta-chaqueo-bd` (sin snapshot final).
3. Distribución de CloudFront (primero se deshabilita) y app de Amplify.
4. Programación del Scheduler, Lambda y sus dos roles.
5. Endpoint, configuración y modelos de SageMaker (el endpoint serverless no cobra sin llamadas, pero se borra igual).
6. Grupos de seguridad, grupo de subredes, parámetros SSM y roles de IAM de Beanstalk.
7. Objetos del bucket S3 creados por el proyecto.
