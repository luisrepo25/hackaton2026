"""CU-03: crea la Lambda de pronostico diario y su programacion en EventBridge Scheduler.
Sin --confirmar solo muestra el plan. Perfil `alerta`, us-east-1."""

import argparse
import io
import json
import sys
import time
import zipfile
from pathlib import Path

import boto3
import pandas as pd

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "ml"))
CUENTA, BUCKET = "677265516068", "alerta-chaqueo-677265516068"
FUNCION, ROL_LAMBDA, ROL_SCHEDULER, PROGRAMA = (
    "alerta-chaqueo-pronostico", "alerta-chaqueo-lambda-rol", "alerta-chaqueo-scheduler-rol", "alerta-chaqueo-diario",
)
ETIQ = [{"Key": "proyecto", "Value": "alerta-chaqueo"}]


def confianza(servicio):
    return json.dumps({"Version": "2012-10-17", "Statement": [{"Effect": "Allow", "Principal": {"Service": servicio}, "Action": "sts:AssumeRole"}]})


def plan():
    print("PLAN (no se crea nada sin --confirmar)")
    print(f"  Entradas  : variables de septiembre 2024 (56 municipios por dia) -> s3://{BUCKET}/entradas/AAAA-MM-DD.json")
    print(f"  IAM       : rol '{ROL_LAMBDA}' (logs, leer entradas/, escribir pronosticos/, invocar el endpoint alerta-chaqueo-riesgo)")
    print(f"              rol '{ROL_SCHEDULER}' (solo invocar la Lambda)")
    print(f"  Lambda    : '{FUNCION}', Python 3.12, 256 MB, 120 s, solo boto3")
    print(f"  Programa  : EventBridge Scheduler '{PROGRAMA}', todos los dias 06:00 America/La_Paz")
    print("  Costo     : Lambda y Scheduler dentro del nivel gratuito; el endpoint serverless cobra centavos por llamada")


def preparar_entradas(s3):
    import inferencia as local

    df = pd.read_parquet(RAIZ / "data" / "dataset" / "dataset.parquet")
    df = df[(df["fecha"] >= "2024-09-01") & (df["fecha"] <= "2024-09-30")]
    columnas = ["municipio_id", *local.VARIABLES]
    n = 0
    for fecha, grupo in df.groupby("fecha"):
        filas = json.loads(grupo[columnas].to_json(orient="records"))
        s3.put_object(Bucket=BUCKET, Key=f"entradas/{str(fecha)[:10]}.json", ContentType="application/json",
                      Body=json.dumps({"fecha": str(fecha)[:10], "filas": filas}).encode("utf-8"))
        n += 1
    print(f"Entradas subidas: {n} dias")


def rol(iam, nombre, servicio, politica):
    try:
        iam.create_role(RoleName=nombre, AssumeRolePolicyDocument=confianza(servicio), Tags=ETIQ)
    except iam.exceptions.EntityAlreadyExistsException:
        pass
    iam.put_role_policy(RoleName=nombre, PolicyName="permisos", PolicyDocument=json.dumps(politica))
    return iam.get_role(RoleName=nombre)["Role"]["Arn"]


def crear(s):
    iam, lam, sch, s3 = s.client("iam"), s.client("lambda"), s.client("scheduler"), s.client("s3")
    preparar_entradas(s3)
    arn_lambda_rol = rol(iam, ROL_LAMBDA, "lambda.amazonaws.com", {
        "Version": "2012-10-17", "Statement": [
            {"Effect": "Allow", "Action": ["logs:CreateLogGroup", "logs:CreateLogStream", "logs:PutLogEvents"], "Resource": "*"},
            {"Effect": "Allow", "Action": ["s3:GetObject"], "Resource": f"arn:aws:s3:::{BUCKET}/entradas/*"},
            {"Effect": "Allow", "Action": ["s3:ListBucket"], "Resource": f"arn:aws:s3:::{BUCKET}", "Condition": {"StringLike": {"s3:prefix": ["entradas/*"]}}},
            {"Effect": "Allow", "Action": ["s3:PutObject"], "Resource": f"arn:aws:s3:::{BUCKET}/pronosticos/*"},
            {"Effect": "Allow", "Action": ["sagemaker:InvokeEndpoint"], "Resource": f"arn:aws:sagemaker:us-east-1:{CUENTA}:endpoint/alerta-chaqueo-riesgo"},
        ]})
    time.sleep(12)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.write(RAIZ / "pipeline" / "lambda_pronostico" / "handler.py", "handler.py")
    parametros = dict(Runtime="python3.12", Role=arn_lambda_rol, Handler="handler.lambda_handler", Timeout=120, MemorySize=256,
                      Environment={"Variables": {"BUCKET": BUCKET, "ENDPOINT": "alerta-chaqueo-riesgo"}})
    try:
        lam.create_function(FunctionName=FUNCION, Code={"ZipFile": buf.getvalue()}, Tags={"proyecto": "alerta-chaqueo"}, **parametros)
    except lam.exceptions.ResourceConflictException:
        lam.update_function_code(FunctionName=FUNCION, ZipFile=buf.getvalue())
    lam.get_waiter("function_active_v2").wait(FunctionName=FUNCION)
    arn_funcion = lam.get_function(FunctionName=FUNCION)["Configuration"]["FunctionArn"]
    arn_sch_rol = rol(iam, ROL_SCHEDULER, "scheduler.amazonaws.com", {
        "Version": "2012-10-17", "Statement": [{"Effect": "Allow", "Action": ["lambda:InvokeFunction"], "Resource": arn_funcion}]})
    time.sleep(12)
    config = dict(Name=PROGRAMA, ScheduleExpression="cron(0 6 * * ? *)", ScheduleExpressionTimezone="America/La_Paz",
                  FlexibleTimeWindow={"Mode": "OFF"}, State="ENABLED",
                  Target={"Arn": arn_funcion, "RoleArn": arn_sch_rol, "Input": "{}"})
    try:
        sch.create_schedule(**config)
    except sch.exceptions.ConflictException:
        sch.update_schedule(**config)
    print("Lista:", arn_funcion)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--confirmar", action="store_true")
    a = ap.parse_args()
    if not a.confirmar:
        plan()
    else:
        sesion = boto3.Session(profile_name="alerta", region_name="us-east-1")
        if sesion.client("sts").get_caller_identity()["Account"] != CUENTA:
            sys.exit("Cuenta distinta. Aborto.")
        crear(sesion)
