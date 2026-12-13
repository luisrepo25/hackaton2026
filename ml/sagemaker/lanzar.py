"""CU-07: lanza el entrenamiento en SageMaker y despliega el endpoint SERVERLESS de riesgo.

    ml\\.venv\\Scripts\\python ml\\sagemaker\\lanzar.py                      # solo muestra el plan, NO crea nada
    ml\\.venv\\Scripts\\python ml\\sagemaker\\lanzar.py --confirmar          # entrena y despliega
    ml\\.venv\\Scripts\\python ml\\sagemaker\\lanzar.py --fase entrenar --confirmar
    ml\\.venv\\Scripts\\python ml\\sagemaker\\lanzar.py --fase desplegar --modelo-s3 s3://.../model.tar.gz --confirmar

Usa SIEMPRE el perfil AWS `alerta` (no hay claves en el codigo). Topes fijos, para no gastar de mas:
1 instancia ml.m5.large para entrenar, y un endpoint serverless de 2048 MB con concurrencia 1.
Nunca se crea un endpoint en tiempo real con instancias ni se usan GPU.
"""

import argparse
import io
import tarfile
import time
from datetime import datetime, timezone
from pathlib import Path

import boto3

PERFIL = "alerta"
REGION = "us-east-1"
CUENTA = "677265516068"
BUCKET = "alerta-chaqueo-677265516068"
ROL = f"arn:aws:iam::{CUENTA}:role/AlertaChaqueoSageMakerRole"
IMAGEN = "683313688378.dkr.ecr.us-east-1.amazonaws.com/sagemaker-xgboost:1.7-1"  # contenedor XGBoost 1.7-1
ENDPOINT = "alerta-chaqueo-riesgo"
DATASET_S3 = f"s3://{BUCKET}/dataset/"
ETIQUETAS = [{"Key": "proyecto", "Value": "alerta-chaqueo"}]

# Topes (no se cambian sin acordarlo)
INSTANCIA_ENTRENAMIENTO = "ml.m5.large"
NUM_INSTANCIAS = 1
MEMORIA_SERVERLESS_MB = 2048
CONCURRENCIA_SERVERLESS = 1
MAX_SEGUNDOS_ENTRENAMIENTO = 1800  # corta el job a los 30 min pase lo que pase
# Alternativa mientras la cuenta no tenga cuota de "training job": un Processing job (la cuota de
# ml.t3.large para processing es 4). Mismo train.py y mismo contenedor, una sola instancia.
INSTANCIA_PROCESSING = "ml.t3.large"

AQUI = Path(__file__).resolve().parent


def sesion():
    s = boto3.Session(profile_name=PERFIL, region_name=REGION)
    cuenta = s.client("sts").get_caller_identity()["Account"]
    if cuenta != CUENTA:
        raise SystemExit(f"El perfil '{PERFIL}' apunta a la cuenta {cuenta}, no a {CUENTA}. No se hace nada.")
    return s


def empaquetar(archivos):
    """tar.gz en memoria. archivos: {nombre_dentro_del_tar: ruta_local}"""
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as tar:
        for nombre, ruta in archivos.items():
            tar.add(ruta, arcname=nombre)
    return buf.getvalue()


def entrenar(s, marca):
    sm, s3 = s.client("sagemaker"), s.client("s3")
    trabajo = f"alerta-chaqueo-train-{marca}"
    clave_codigo = f"codigo/{trabajo}/sourcedir.tar.gz"
    s3.put_object(
        Bucket=BUCKET,
        Key=clave_codigo,
        Body=empaquetar({"train.py": AQUI / "train.py", "requirements.txt": AQUI / "requirements.txt"}),
    )
    sm.create_training_job(
        TrainingJobName=trabajo,
        RoleArn=ROL,
        AlgorithmSpecification={"TrainingImage": IMAGEN, "TrainingInputMode": "File"},
        HyperParameters={  # modo script: el contenedor baja y ejecuta train.py (valores en JSON)
            "sagemaker_program": '"train.py"',
            "sagemaker_submit_directory": f'"s3://{BUCKET}/{clave_codigo}"',
            "sagemaker_region": f'"{REGION}"',
            "sagemaker_job_name": f'"{trabajo}"',
            "sagemaker_container_log_level": "20",
        },
        InputDataConfig=[
            {
                "ChannelName": "train",
                "ContentType": "application/x-parquet",
                "DataSource": {
                    "S3DataSource": {
                        "S3DataType": "S3Prefix",
                        "S3Uri": DATASET_S3,
                        "S3DataDistributionType": "FullyReplicated",
                    }
                },
            }
        ],
        OutputDataConfig={"S3OutputPath": f"s3://{BUCKET}/modelos/"},
        ResourceConfig={"InstanceType": INSTANCIA_ENTRENAMIENTO, "InstanceCount": NUM_INSTANCIAS, "VolumeSizeInGB": 5},
        StoppingCondition={"MaxRuntimeInSeconds": MAX_SEGUNDOS_ENTRENAMIENTO},
        Tags=ETIQUETAS,
    )
    print(f"Training job creado: {trabajo} ({INSTANCIA_ENTRENAMIENTO} x{NUM_INSTANCIAS}). Esperando...", flush=True)
    ultimo = None
    while True:
        d = sm.describe_training_job(TrainingJobName=trabajo)
        estado = f"{d['TrainingJobStatus']} / {d.get('SecondaryStatus', '')}"
        if estado != ultimo:
            print(f"  {estado}", flush=True)
            ultimo = estado
        if d["TrainingJobStatus"] in ("Completed", "Failed", "Stopped"):
            break
        time.sleep(30)
    if d["TrainingJobStatus"] != "Completed":
        motivo = d.get("FailureReason", "sin detalle")
        raise SystemExit(
            f"El entrenamiento termino en {d['TrainingJobStatus']}: {motivo}\n"
            f"Logs: CloudWatch, grupo /aws/sagemaker/TrainingJobs, flujo {trabajo}/..."
        )
    modelo_s3 = d["ModelArtifacts"]["S3ModelArtifacts"]
    print(f"Entrenamiento listo ({d.get('BillableTimeInSeconds', '?')} s facturables). Modelo: {modelo_s3}")
    return modelo_s3


def procesar(s, marca):
    """Entrena con un Processing job (train.py en el contenedor XGBoost 1.7-1) y devuelve el model.tar.gz."""
    sm, s3 = s.client("sagemaker"), s.client("s3")
    trabajo = f"alerta-chaqueo-proc-{marca}"
    clave_codigo = f"codigo/{trabajo}/train.py"
    s3.put_object(Bucket=BUCKET, Key=clave_codigo, Body=(AQUI / "train.py").read_bytes())
    prefijo_salida = f"modelos/{trabajo}/salida/"
    sm.create_processing_job(
        ProcessingJobName=trabajo,
        RoleArn=ROL,
        AppSpecification={
            "ImageUri": IMAGEN,
            # El contenedor no instala requirements.txt solo (eso lo hace el modo script): se instala aqui.
            "ContainerEntrypoint": [
                "bash",
                "-c",
                "pip install -q 'pyarrow>=12,<17' && python3 /opt/ml/processing/code/train.py",
            ],
        },
        Environment={"SM_CHANNEL_TRAIN": "/opt/ml/processing/input/data", "SM_MODEL_DIR": "/opt/ml/processing/model"},
        ProcessingInputs=[
            {
                "InputName": "dataset",
                "S3Input": {
                    "S3Uri": DATASET_S3,
                    "LocalPath": "/opt/ml/processing/input/data",
                    "S3DataType": "S3Prefix",
                    "S3InputMode": "File",
                },
            },
            {
                "InputName": "code",
                "S3Input": {
                    "S3Uri": f"s3://{BUCKET}/{clave_codigo}",
                    "LocalPath": "/opt/ml/processing/code",
                    "S3DataType": "S3Prefix",
                    "S3InputMode": "File",
                },
            },
        ],
        ProcessingOutputConfig={
            "Outputs": [
                {
                    "OutputName": "modelo",
                    "S3Output": {
                        "S3Uri": f"s3://{BUCKET}/{prefijo_salida}",
                        "LocalPath": "/opt/ml/processing/model",
                        "S3UploadMode": "EndOfJob",
                    },
                }
            ]
        },
        ProcessingResources={
            "ClusterConfig": {"InstanceCount": 1, "InstanceType": INSTANCIA_PROCESSING, "VolumeSizeInGB": 5}
        },
        StoppingCondition={"MaxRuntimeInSeconds": MAX_SEGUNDOS_ENTRENAMIENTO},
        Tags=ETIQUETAS,
    )
    print(f"Processing job creado: {trabajo} ({INSTANCIA_PROCESSING} x1). Esperando...", flush=True)
    ultimo = None
    while True:
        d = sm.describe_processing_job(ProcessingJobName=trabajo)
        if d["ProcessingJobStatus"] != ultimo:
            print(f"  {d['ProcessingJobStatus']}", flush=True)
            ultimo = d["ProcessingJobStatus"]
        if d["ProcessingJobStatus"] in ("Completed", "Failed", "Stopped"):
            break
        time.sleep(30)
    if d["ProcessingJobStatus"] != "Completed":
        raise SystemExit(
            f"El processing job termino en {d['ProcessingJobStatus']}: {d.get('FailureReason', 'sin detalle')}\n"
            f"Logs: CloudWatch, grupo /aws/sagemaker/ProcessingJobs, flujo {trabajo}/..."
        )
    archivos = {}
    for nombre in ("propagacion.json", "inicio.json", "meta.json"):
        archivos[nombre] = s3.get_object(Bucket=BUCKET, Key=prefijo_salida + nombre)["Body"].read()
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as tar:
        for nombre, datos in archivos.items():
            info = tarfile.TarInfo(nombre)
            info.size = len(datos)
            tar.addfile(info, io.BytesIO(datos))
    clave = f"modelos/{trabajo}/model.tar.gz"
    s3.put_object(Bucket=BUCKET, Key=clave, Body=buf.getvalue())
    print(f"Entrenamiento listo. Modelo: s3://{BUCKET}/{clave}")
    return f"s3://{BUCKET}/{clave}"


def subir_modelo_local(s, carpeta, marca):
    """Sube a S3 modelos entrenados fuera de SageMaker (con xgboost 1.7.6, el mismo del contenedor).
    Es un respaldo para cuando la cuenta no tiene cuota de entrenamiento; queda anotado en docs/aws-recursos.md."""
    carpeta = Path(carpeta)
    archivos = {nombre: carpeta / nombre for nombre in ("propagacion.json", "inicio.json", "meta.json")}
    faltan = [n for n, r in archivos.items() if not r.exists()]
    if faltan:
        raise SystemExit(f"Faltan archivos en {carpeta}: {faltan}")
    clave = f"modelos/local-{marca}/model.tar.gz"
    s.client("s3").put_object(Bucket=BUCKET, Key=clave, Body=empaquetar(archivos))
    print(f"Modelos locales subidos: s3://{BUCKET}/{clave}")
    return f"s3://{BUCKET}/{clave}"


def desplegar(s, modelo_s3, marca):
    """Agrega code/inference.py al model.tar.gz, crea el modelo y el endpoint serverless."""
    sm, s3 = s.client("sagemaker"), s.client("s3")
    bucket, clave = modelo_s3.replace("s3://", "").split("/", 1)
    original = s3.get_object(Bucket=bucket, Key=clave)["Body"].read()
    buf = io.BytesIO()
    with tarfile.open(fileobj=io.BytesIO(original), mode="r:gz") as src, tarfile.open(fileobj=buf, mode="w:gz") as dst:
        for miembro in src.getmembers():
            dst.addfile(miembro, src.extractfile(miembro) if miembro.isfile() else None)
        dst.add(AQUI / "inference.py", arcname="code/inference.py")
    clave_final = f"modelos/despliegue-{marca}/model.tar.gz"
    s3.put_object(Bucket=BUCKET, Key=clave_final, Body=buf.getvalue())

    nombre = f"alerta-chaqueo-riesgo-{marca}"
    sm.create_model(
        ModelName=nombre,
        ExecutionRoleArn=ROL,
        PrimaryContainer={
            "Image": IMAGEN,
            "ModelDataUrl": f"s3://{BUCKET}/{clave_final}",
            "Environment": {
                "SAGEMAKER_PROGRAM": "inference.py",
                "SAGEMAKER_SUBMIT_DIRECTORY": "/opt/ml/model/code",
                "SAGEMAKER_REGION": REGION,
            },
        },
        Tags=ETIQUETAS,
    )
    sm.create_endpoint_config(  # sin InstanceType: serverless
        EndpointConfigName=nombre,
        ProductionVariants=[
            {
                "VariantName": "AllTraffic",
                "ModelName": nombre,
                "ServerlessConfig": {
                    "MemorySizeInMB": MEMORIA_SERVERLESS_MB,
                    "MaxConcurrency": CONCURRENCIA_SERVERLESS,
                },
            }
        ],
        Tags=ETIQUETAS,
    )
    existentes = [e["EndpointName"] for e in sm.list_endpoints(NameContains=ENDPOINT)["Endpoints"]]
    if ENDPOINT in existentes:
        sm.update_endpoint(EndpointName=ENDPOINT, EndpointConfigName=nombre)
        print(f"Endpoint {ENDPOINT} existente: actualizando con la configuracion {nombre}", flush=True)
    else:
        sm.create_endpoint(EndpointName=ENDPOINT, EndpointConfigName=nombre, Tags=ETIQUETAS)
        print(
            f"Endpoint {ENDPOINT} creado (serverless {MEMORIA_SERVERLESS_MB} MB, concurrencia "
            f"{CONCURRENCIA_SERVERLESS}). Esperando...",
            flush=True,
        )
    sm.get_waiter("endpoint_in_service").wait(EndpointName=ENDPOINT, WaiterConfig={"Delay": 20, "MaxAttempts": 45})
    print(f"Endpoint {ENDPOINT} en servicio. Modelo {nombre}.")


def plan(fase, modelo_s3):
    print("PLAN (no se crea nada sin --confirmar)")
    print(f"  Perfil/region/cuenta : {PERFIL} / {REGION} / {CUENTA}")
    if fase in ("entrenar", "todo"):
        print(
            f"  Entrenamiento        : 1 training job, {INSTANCIA_ENTRENAMIENTO} x{NUM_INSTANCIAS}, "
            f"tope {MAX_SEGUNDOS_ENTRENAMIENTO // 60} min, imagen XGBoost 1.7-1"
        )
        print(f"                         datos {DATASET_S3} -> salida s3://{BUCKET}/modelos/")
    if fase == "procesar":
        print(
            f"  Entrenamiento        : 1 Processing job, {INSTANCIA_PROCESSING} x1, tope {MAX_SEGUNDOS_ENTRENAMIENTO // 60} min, "
            f"mismo train.py e imagen XGBoost 1.7-1 (no es un training job: la cuota esta en 0)"
        )
        print(f"                         datos {DATASET_S3} -> salida s3://{BUCKET}/modelos/")
    if fase in ("desplegar", "todo", "procesar"):
        print(
            f"  Despliegue           : modelo + configuracion + endpoint SERVERLESS '{ENDPOINT}' "
            f"({MEMORIA_SERVERLESS_MB} MB, concurrencia {CONCURRENCIA_SERVERLESS}, sin instancias)"
        )
        print(f"  Modelo a desplegar   : {modelo_s3 or 'el que produzca el entrenamiento'}")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--fase", choices=["entrenar", "procesar", "desplegar", "todo"], default="todo")
    ap.add_argument("--modelo-s3", help="model.tar.gz ya entrenado (solo para --fase desplegar)")
    ap.add_argument(
        "--modelo-local", help="carpeta con propagacion.json, inicio.json y meta.json entrenados con xgboost 1.7.6"
    )
    ap.add_argument("--confirmar", action="store_true", help="sin esto solo se muestra el plan")
    a = ap.parse_args()
    if a.fase == "desplegar" and not (a.modelo_s3 or a.modelo_local):
        raise SystemExit("--fase desplegar necesita --modelo-s3 o --modelo-local")
    plan(a.fase, a.modelo_s3 or (f"{a.modelo_local} (entrenado fuera de SageMaker)" if a.modelo_local else None))
    if not a.confirmar:
        return
    s = sesion()
    marca = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    modelo = a.modelo_s3
    if a.modelo_local:
        modelo = subir_modelo_local(s, a.modelo_local, marca)
    if a.fase in ("entrenar", "todo"):
        modelo = entrenar(s, marca)
    if a.fase == "procesar":
        modelo = procesar(s, marca)
    if a.fase in ("desplegar", "todo", "procesar"):
        desplegar(s, modelo, marca)


if __name__ == "__main__":
    main()
