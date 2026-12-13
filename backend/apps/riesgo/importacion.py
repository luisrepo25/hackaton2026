"""CU-03 / CU-04: importacion idempotente de resultados del pipeline desde S3."""

import hmac
import json

import boto3
from django.conf import settings
from django.core.cache import cache
from django.db import connection, transaction

from apps.riesgo.models import ModeloVersion
from common.errores import ErrorApi


def obtener_import_token() -> str:
    """Lee el token de importacion desde SSM Parameter Store o variable de entorno."""
    env_token = getattr(settings, "IMPORT_TOKEN", "")
    if env_token:
        return env_token
    param = getattr(settings, "IMPORT_TOKEN_PARAM", "/alerta-chaqueo/import-token")
    ssm = boto3.client("ssm", region_name=getattr(settings, "AWS_REGION", "us-east-1"))
    return ssm.get_parameter(Name=param, WithDecryption=True)["Parameter"]["Value"]


def validar_token(cabecera: str | None) -> None:
    if not cabecera:
        raise ErrorApi("token_faltante", "Falta el token de importación.", 401)
    esperado = obtener_import_token()
    if not hmac.compare_digest(cabecera, esperado):
        raise ErrorApi("token_invalido", "Token de importación inválido.", 403)


def _leer_json_s3(s3, bucket: str, clave: str):
    cuerpo = s3.get_object(Bucket=bucket, Key=clave)["Body"].read()
    return json.loads(cuerpo.decode("utf-8"))


def importar_desde_s3(fecha_objetivo, s3_prefix: str) -> dict:
    """Upsert idempotente sobre uq_prediccion y uq_recomendacion dentro de transaction.atomic()."""
    bucket = getattr(settings, "S3_BUCKET", "") or ""
    if not bucket:
        raise ErrorApi("config_incompleta", "No hay bucket S3 configurado.", 500)

    s3 = boto3.client("s3", region_name=getattr(settings, "AWS_REGION", "us-east-1"))
    prefijo = s3_prefix.strip("/")
    datos_pred = _leer_json_s3(s3, bucket, f"{prefijo}/predicciones.json")
    predicciones = datos_pred.get("predicciones", [])

    try:
        datos_rec = _leer_json_s3(s3, bucket, f"{prefijo}/recomendaciones.json")
        recomendaciones = datos_rec.get("recomendaciones", [])
    except s3.exceptions.NoSuchKey:
        recomendaciones = []

    with transaction.atomic():
        modelo = ModeloVersion.objects.filter(activo=True).order_by("-id").first()
        if modelo is None:
            modelo = ModeloVersion.objects.order_by("-id").first()
        if modelo is None:
            raise ErrorApi("sin_modelo", "No existe ninguna versión de modelo registrada.", 500)

        with connection.cursor() as cur:
            cur.execute(
                "INSERT INTO ejecucion_pipeline (fecha_objetivo, tipo, estado, modelo_version_id) "
                "VALUES (%s, 'diaria', 'en_curso', %s) RETURNING id",
                [fecha_objetivo, modelo.id],
            )
            ejecucion_id = cur.fetchone()[0]

            pred_ids: dict[int, int] = {}
            for item in predicciones:
                cur.execute(
                    "INSERT INTO prediccion_riesgo "
                    "(municipio_id, fecha_objetivo, ejecucion_id, probabilidad, tipo_riesgo, datos_parciales) "
                    "VALUES (%s, %s, %s, %s, %s, %s) "
                    "ON CONFLICT ON CONSTRAINT uq_prediccion DO UPDATE SET "
                    "ejecucion_id = EXCLUDED.ejecucion_id, "
                    "probabilidad = EXCLUDED.probabilidad, "
                    "tipo_riesgo = EXCLUDED.tipo_riesgo, "
                    "datos_parciales = EXCLUDED.datos_parciales "
                    "RETURNING id",
                    [
                        item["municipio_id"],
                        fecha_objetivo,
                        ejecucion_id,
                        item["probabilidad"],
                        item.get("tipo_riesgo", "propagacion"),
                        bool(item.get("datos_parciales", False)),
                    ],
                )
                pid = cur.fetchone()[0]
                pred_ids[item["municipio_id"]] = pid

                cur.execute("DELETE FROM prediccion_factor WHERE prediccion_id = %s", [pid])
                for fac in item.get("factores", []):
                    cur.execute(
                        "INSERT INTO prediccion_factor "
                        "(prediccion_id, orden, variable_codigo, valor, contribucion) "
                        "VALUES (%s, %s, %s, %s, %s)",
                        [pid, fac["orden"], fac["variable_codigo"], fac["valor"], fac["contribucion"]],
                    )

            for rec in recomendaciones:
                pid = pred_ids.get(rec["municipio_id"])
                if pid is None:
                    continue
                cur.execute(
                    "INSERT INTO recomendacion "
                    "(prediccion_id, perfil_codigo, titular, origen, modelo_llm, bloqueado_guardrail) "
                    "VALUES (%s, %s, %s, %s, %s, %s) "
                    "ON CONFLICT ON CONSTRAINT uq_recomendacion DO UPDATE SET "
                    "titular = EXCLUDED.titular, "
                    "origen = EXCLUDED.origen, "
                    "modelo_llm = EXCLUDED.modelo_llm, "
                    "bloqueado_guardrail = EXCLUDED.bloqueado_guardrail "
                    "RETURNING id",
                    [
                        pid,
                        rec["perfil_codigo"],
                        rec["titular"],
                        rec.get("origen", "plantilla"),
                        rec.get("modelo_llm"),
                        bool(rec.get("bloqueado_guardrail", False)),
                    ],
                )
                rid = cur.fetchone()[0]
                cur.execute("DELETE FROM recomendacion_accion WHERE recomendacion_id = %s", [rid])
                for orden, texto in enumerate(rec.get("acciones", []), 1):
                    cur.execute(
                        "INSERT INTO recomendacion_accion (recomendacion_id, orden, texto) VALUES (%s, %s, %s)",
                        [rid, orden, texto],
                    )

            cur.execute("UPDATE ejecucion_pipeline SET estado = 'exitosa' WHERE id = %s", [ejecucion_id])

    with connection.cursor() as cur:
        cur.execute("REFRESH MATERIALIZED VIEW CONCURRENTLY analitica.fact_riesgo_diario")

    cache.delete(f"mapa_riesgo:{fecha_objetivo}")
    return {
        "fecha_objetivo": fecha_objetivo.isoformat(),
        "predicciones_importadas": len(pred_ids),
        "recomendaciones_importadas": len(recomendaciones),
    }
