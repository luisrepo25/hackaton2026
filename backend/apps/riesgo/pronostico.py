"""CU-03: ultimo pronostico diario que dejo la Lambda en S3 (pronosticos/AAAA-MM-DD.json). Solo lectura."""

import json

import boto3
from botocore.exceptions import BotoCoreError, ClientError
from django.conf import settings
from django.core.cache import cache

from common.zona import LA_PAZ

CACHE_SEGUNDOS = 600
UMBRAL_ALTO = 0.5


class PronosticoNoDisponible(Exception):
    pass


def ultimo_pronostico():
    """Resumen del archivo mas reciente de pronosticos/, o None si todavia no hay ninguno."""
    resumen = cache.get("pronostico:ultimo")
    if resumen is not None:
        return resumen
    if not settings.S3_BUCKET:
        return None
    try:
        s3 = boto3.client("s3", region_name=settings.AWS_REGION)
        objetos = []
        for pagina in s3.get_paginator("list_objects_v2").paginate(Bucket=settings.S3_BUCKET, Prefix="pronosticos/"):
            objetos += [o for o in pagina.get("Contents", []) if o["Key"].endswith(".json")]
        if not objetos:
            return None
        ultimo = max(objetos, key=lambda o: o["Key"])
        datos = json.loads(s3.get_object(Bucket=settings.S3_BUCKET, Key=ultimo["Key"])["Body"].read())
    except (BotoCoreError, ClientError, ValueError) as exc:
        raise PronosticoNoDisponible(str(exc)) from exc
    predicciones = datos.get("predicciones", [])
    resumen = {
        "fecha_variables": datos.get("fecha_variables"),
        "municipios": len(predicciones),
        "con_probabilidad_alta": sum(1 for p in predicciones if p.get("probabilidad", 0) >= UMBRAL_ALTO),
        "endpoint": datos.get("endpoint"),
        "generado_en": ultimo["LastModified"].astimezone(LA_PAZ).isoformat(),
    }
    cache.set("pronostico:ultimo", resumen, CACHE_SEGUNDOS)
    return resumen
