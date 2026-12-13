"""Sube una version nueva del backend (data/despliegue/backend.zip) al entorno de Beanstalk existente.
Ejecutar antes pipeline/empaquetar_backend.py. Perfil `alerta`, us-east-1."""

import sys
import time
from datetime import datetime

import boto3

CUENTA, BUCKET = "677265516068", "alerta-chaqueo-677265516068"
APP, ENTORNO = "alerta-chaqueo", "alerta-chaqueo-api"

s = boto3.Session(profile_name="alerta", region_name="us-east-1")
if s.client("sts").get_caller_identity()["Account"] != CUENTA:
    sys.exit("Cuenta distinta. Aborto.")
eb, s3 = s.client("elasticbeanstalk"), s.client("s3")
marca = datetime.now().strftime("%Y%m%d-%H%M%S")
clave = f"despliegue/backend-{marca}.zip"
s3.upload_file("data/despliegue/backend.zip", BUCKET, clave)
eb.create_application_version(ApplicationName=APP, VersionLabel=marca, SourceBundle={"S3Bucket": BUCKET, "S3Key": clave})
eb.update_environment(EnvironmentName=ENTORNO, VersionLabel=marca)
print("Actualizando a", marca, flush=True)
time.sleep(20)
while True:
    e = eb.describe_environments(EnvironmentNames=[ENTORNO])["Environments"][0]
    print(" ", e["Status"], e.get("Health"), e["VersionLabel"], flush=True)
    if e["Status"] == "Ready":
        break
    time.sleep(20)
