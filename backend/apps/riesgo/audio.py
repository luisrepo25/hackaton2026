"""CU-12: audio de la recomendacion con Amazon Polly. El texto sale solo de la BD (nunca de un modelo generativo)."""

import boto3
from botocore.exceptions import BotoCoreError, ClientError
from django.conf import settings
from django.core.cache import cache

LIMITE_CARACTERES = 1500
CACHE_SEGUNDOS = 3600


class AudioNoDisponible(Exception):
    pass


def texto_para_voz(municipio_nombre, detalle):
    """Frase corta y en espanol sencillo: municipio, nivel y acciones del perfil."""
    partes = [f"{municipio_nombre}. Riesgo {detalle['riesgo']['nivel_nombre'].lower()}."]
    rec = detalle.get("recomendacion")
    if rec:
        partes.append(rec["titular"].rstrip(".") + ".")
        partes.extend(a.rstrip(".") + "." for a in rec["acciones"])
    return " ".join(partes)[:LIMITE_CARACTERES]


def sintetizar(texto, clave_cache):
    """Devuelve bytes MP3. Guarda en cache para no repetir llamadas a Polly (el texto de un dia no cambia)."""
    audio = cache.get(clave_cache)
    if audio is not None:
        return audio
    try:
        cliente = boto3.client("polly", region_name=settings.AWS_REGION)
        respuesta = cliente.synthesize_speech(
            Text=texto,
            OutputFormat="mp3",
            VoiceId=settings.POLLY_VOICE_ID,
            Engine=settings.POLLY_ENGINE,
            LanguageCode="es-US",
        )
        audio = respuesta["AudioStream"].read()
    except (BotoCoreError, ClientError) as exc:
        raise AudioNoDisponible(str(exc)) from exc
    cache.set(clave_cache, audio, CACHE_SEGUNDOS)
    return audio
