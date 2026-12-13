"""CU-03: pronostico diario. EventBridge Scheduler la invoca a las 06:00 (hora de Bolivia).
Lee las variables del dia desde S3 (entradas/AAAA-MM-DD.json), pide la prediccion al endpoint serverless de
SageMaker y guarda el resultado en S3 (pronosticos/AAAA-MM-DD.json). Solo usa boto3 (viene en Lambda)."""

import json
import os

import boto3

BUCKET = os.environ["BUCKET"]
ENDPOINT = os.environ.get("ENDPOINT", "alerta-chaqueo-riesgo")
s3 = boto3.client("s3")
runtime = boto3.client("sagemaker-runtime")


def _ultima_fecha():
    """Sin fecha en el evento: la entrada mas reciente que haya en S3."""
    claves = []
    for pagina in s3.get_paginator("list_objects_v2").paginate(Bucket=BUCKET, Prefix="entradas/"):
        claves += [o["Key"] for o in pagina.get("Contents", []) if o["Key"].endswith(".json")]
    if not claves:
        raise RuntimeError("No hay entradas en s3://%s/entradas/" % BUCKET)
    return sorted(claves)[-1].split("/")[-1].removesuffix(".json")


def lambda_handler(event, context):
    fecha = (event or {}).get("fecha") or _ultima_fecha()
    entrada = json.loads(s3.get_object(Bucket=BUCKET, Key=f"entradas/{fecha}.json")["Body"].read())
    respuesta = runtime.invoke_endpoint(
        EndpointName=ENDPOINT,
        ContentType="application/json",
        Accept="application/json",
        Body=json.dumps({"filas": entrada["filas"]}),
    )
    predicciones = json.loads(respuesta["Body"].read())["predicciones"]
    salida = {"fecha_variables": fecha, "endpoint": ENDPOINT, "total": len(predicciones), "predicciones": predicciones}
    s3.put_object(
        Bucket=BUCKET,
        Key=f"pronosticos/{fecha}.json",
        Body=json.dumps(salida, ensure_ascii=False).encode("utf-8"),
        ContentType="application/json",
    )
    altos = sum(1 for p in predicciones if p["probabilidad"] >= 0.5)
    return {"fecha_variables": fecha, "municipios": len(predicciones), "con_probabilidad_alta": altos,
            "salida": f"s3://{BUCKET}/pronosticos/{fecha}.json"}
