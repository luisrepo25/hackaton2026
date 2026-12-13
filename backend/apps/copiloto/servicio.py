"""Servicio de streaming SSE con Amazon Bedrock (Nova Lite + Guardrails) y respaldo desde BD (CU-05)."""

import hashlib
import json
import logging
import time
import unicodedata

import boto3
from botocore.config import Config
from django.conf import settings
from django.db import connection

from apps.copiloto.models import ConsultaCopiloto
from apps.copiloto.prompts import SYSTEM_PROMPT, construir_prompt_usuario

logger = logging.getLogger(__name__)

LIMITE_CONSULTAS_HORA = 20
TIMEOUT_SEGUNDOS = 10
MENSAJE_GUARDRAIL = (
    "No puedo responder esa consulta de esa forma. Recuerda que nunca debes quemar sin "
    "autorización de la ABT y que debes seguir las medidas de prevención vigentes."
)


def calcular_cliente_hash(ip: str, user_agent: str) -> str:
    crudo = f"{ip}|{user_agent}|{settings.SECRET_KEY}".encode("utf-8")
    return hashlib.sha256(crudo).hexdigest()


def consultas_ultima_hora(cliente_hash: str) -> int:
    with connection.cursor() as cur:
        cur.execute("SELECT fn_consultas_ultima_hora(%s)", [cliente_hash])
        return cur.fetchone()[0]


def _cliente_bedrock():
    return boto3.client(
        "bedrock-runtime",
        region_name=settings.AWS_REGION,
        config=Config(connect_timeout=5, read_timeout=TIMEOUT_SEGUNDOS, retries={"max_attempts": 1}),
    )


def _evento_sse(nombre: str, datos: dict) -> str:
    return f"event: {nombre}\ndata: {json.dumps(datos, ensure_ascii=False)}\n\n"


_TEMAS = (
    ("clima", ("clima", "lluvia", "llover", "temperatura", "calor", "viento", "humedad")),
    ("causas", ("por que", "porque", "factor", "causa", "razon", "pesa", "motivo")),
    ("humo", ("humo", "ventana", "nino", "mayor", "salud", "respir", "aire")),
    ("prioridad", ("prioridad", "propag", "extend", "rapid", "brigada", "urgente")),
)


def _tema(pregunta: str) -> str:
    """Clasifica la pregunta por palabras clave (sin tildes) para que el respaldo no sea siempre igual."""
    limpia = unicodedata.normalize("NFD", pregunta.lower())
    limpia = "".join(c for c in limpia if unicodedata.category(c) != "Mn")
    for tema, claves in _TEMAS:
        if any(c in limpia for c in claves):
            return tema
    return "accion"


def texto_respaldo(municipio: dict, fecha_real: str, detalle: dict, pregunta: str = "") -> str:
    """Respuesta determinista basada solo en la BD cuando Bedrock falla o excede el timeout.

    Elige qué dato de la BD resaltar según el tema de la pregunta.
    """
    riesgo = detalle["riesgo"]
    rec = detalle["recomendacion"]
    nivel = riesgo["nivel_nombre"].lower()
    porcentaje = round(riesgo["probabilidad"] * 100)
    factores = ", ".join(f["texto"] for f in detalle["factores"])
    clima = detalle["clima"]
    acciones = " ".join(f"- {a}." for a in rec["acciones"]) if rec else ""
    accion = f"{rec['titular']}. {acciones}".strip() if rec else f"Riesgo {nivel} en {municipio['nombre']}."

    tema = _tema(pregunta)
    if tema == "clima" and clima:
        base = (
            f"Temperatura máxima de {clima['temp_max_c']} C, humedad mínima de {clima['humedad_min_pct']} %, "
            f"viento de hasta {clima['viento_max_kmh']} km/h y lluvia de {clima['precipitacion_mm']} mm."
        )
    elif tema == "causas" and factores:
        base = f"El riesgo es {nivel} ({porcentaje} %) por estas razones: {factores}."
    elif tema == "prioridad":
        tipo = "propagación de fuego que ya existe" if riesgo["tipo_riesgo"] == "propagacion" else "inicio de fuego nuevo"
        base = f"Riesgo {nivel} ({porcentaje} %), de {tipo}. {factores + '.' if factores else ''} {accion}"
    elif tema == "humo":
        base = f"Riesgo {nivel}. Para cuidarte del humo: {acciones or accion}"
    else:
        base = accion
    return (
        f"Según los datos del {fecha_real} para {municipio['nombre']} (riesgo {nivel}): "
        f"{' '.join(base.split())} Recuerda no quemar sin autorización de la ABT."
    )


def _invocar_stream(prompt_usuario: str):
    kwargs = {
        "modelId": settings.BEDROCK_MODEL_ID,
        "system": [{"text": SYSTEM_PROMPT}],
        "messages": [{"role": "user", "content": [{"text": prompt_usuario}]}],
        "inferenceConfig": {"maxTokens": 300, "temperature": 0.2},
    }
    if settings.BEDROCK_GUARDRAIL_ID and settings.BEDROCK_GUARDRAIL_VERSION:
        kwargs["guardrailConfig"] = {
            "guardrailIdentifier": settings.BEDROCK_GUARDRAIL_ID,
            "guardrailVersion": settings.BEDROCK_GUARDRAIL_VERSION,
        }
    respuesta = _cliente_bedrock().converse_stream(**kwargs)
    return respuesta.get("stream", ())


def stream_copiloto(
    cliente_hash: str,
    municipio: dict,
    perfil_codigo: str,
    perfil_nombre: str,
    fecha_real,
    es_respaldo: bool,
    detalle: dict,
    pregunta: str,
):
    """Generador SSE: emite meta, deltas de texto y done; registra la consulta en BD."""
    fecha_iso = fecha_real.isoformat()
    yield _evento_sse(
        "meta",
        {
            "municipio": municipio,
            "fecha_real": fecha_iso,
            "es_respaldo": es_respaldo,
            "perfil": perfil_codigo,
            "nivel": detalle["riesgo"]["nivel"],
            "nivel_nombre": detalle["riesgo"]["nivel_nombre"],
        },
    )

    prompt_usuario = construir_prompt_usuario(municipio, fecha_iso, es_respaldo, detalle, perfil_nombre, pregunta)
    inicio = time.monotonic()
    fragmentos: list[str] = []
    tokens_entrada = None
    tokens_salida = None
    bloqueado = False
    origen = "bedrock"
    modelo_usado = settings.BEDROCK_MODEL_ID

    try:
        for evento in _invocar_stream(prompt_usuario):
            if "contentBlockDelta" in evento:
                texto = evento["contentBlockDelta"].get("delta", {}).get("text", "")
                if texto:
                    fragmentos.append(texto)
                    yield _evento_sse("delta", {"texto": texto})
            elif "messageStop" in evento:
                if evento["messageStop"].get("stopReason") == "guardrail_intervened":
                    bloqueado = True
            elif "metadata" in evento:
                uso = evento["metadata"].get("usage", {})
                tokens_entrada = uso.get("inputTokens", tokens_entrada)
                tokens_salida = uso.get("outputTokens", tokens_salida)

        if bloqueado and not fragmentos:
            fragmentos.append(MENSAJE_GUARDRAIL)
            yield _evento_sse("delta", {"texto": MENSAJE_GUARDRAIL})
        elif not fragmentos:
            raise RuntimeError("Respuesta vacia de Bedrock")
    except Exception:
        logger.exception("Bedrock falló; se responde con el respaldo")
        origen = "respaldo"
        modelo_usado = None
        if not fragmentos:
            respaldo = texto_respaldo(municipio, fecha_iso, detalle, pregunta)
            fragmentos.append(respaldo)
            yield _evento_sse("delta", {"texto": respaldo})

    latencia_ms = int((time.monotonic() - inicio) * 1000)
    respuesta_completa = "".join(fragmentos)
    ConsultaCopiloto.objects.create(
        cliente_hash=cliente_hash,
        municipio_id=municipio["id"],
        perfil_id=perfil_codigo,
        fecha_contexto=fecha_real,
        pregunta=pregunta,
        respuesta=respuesta_completa,
        bloqueado_guardrail=bloqueado,
        modelo_llm=modelo_usado,
        tokens_entrada=tokens_entrada,
        tokens_salida=tokens_salida,
        latencia_ms=latencia_ms,
    )
    yield _evento_sse(
        "done",
        {
            "origen": origen,
            "bloqueado_guardrail": bloqueado,
            "fecha_real": fecha_iso,
        },
    )
