from django.http import HttpResponse
from rest_framework.decorators import api_view
from rest_framework.response import Response

from apps.riesgo import audio, pronostico, servicios
from apps.riesgo.models import Perfil
from apps.territorio.models import Municipio
from common.errores import ErrorApi, parsear_fecha
from common.zona import manana


def _fechas(request):
    """(fecha pedida, fecha real con datos). Sin fecha = mañana en America/La_Paz."""
    texto = request.query_params.get("fecha")
    fecha = parsear_fecha(texto) if texto else manana()
    fecha_real = servicios.fecha_disponible(fecha)
    if fecha_real is None:
        raise ErrorApi("sin_datos", "Todavía no hay datos de riesgo para mostrar.", 404)
    return fecha, fecha_real


def _encabezado(fecha, fecha_real):
    return {"fecha": fecha.isoformat(), "fecha_real": fecha_real.isoformat(), "es_respaldo": fecha_real != fecha}


@api_view(["GET"])
def mapa_riesgo(request):
    """CU-01 / CU-06: riesgo de todos los municipios como GeoJSON."""
    fecha, fecha_real = _fechas(request)
    return Response({**_encabezado(fecha, fecha_real), **servicios.mapa_geojson(fecha_real)})


@api_view(["GET"])
def fechas_riesgo(request):
    """CU-06: fechas con datos, para el selector del replay."""
    fechas = servicios.fechas_con_datos()
    return Response(
        {
            "fechas": [f.isoformat() for f in fechas],
            "primera": fechas[0].isoformat() if fechas else None,
            "ultima": fechas[-1].isoformat() if fechas else None,
        }
    )


@api_view(["GET"])
def detalle_municipio(request, municipio_id):
    """CU-02 / CU-04: nivel, probabilidad, 3 factores en texto, recomendacion del perfil y clima."""
    perfil_codigo = request.query_params.get("perfil", "productor")
    if not Perfil.objects.filter(codigo=perfil_codigo).exists():
        raise ErrorApi("perfil_invalido", "El perfil debe ser productor, ciudad u operador.")
    municipio = (
        Municipio.objects.filter(id=municipio_id, activo=True).values("id", "nombre", "provincia__nombre").first()
    )
    if municipio is None:
        raise ErrorApi("no_encontrado", "No encontramos ese municipio.", 404)

    fecha, fecha_real = _fechas(request)
    detalle = servicios.detalle_municipio_datos(municipio_id, fecha_real, perfil_codigo)
    if detalle is None:
        raise ErrorApi("sin_datos", "Todavía no hay datos de riesgo para este municipio.", 404)

    return Response(
        {
            **_encabezado(fecha, fecha_real),
            "municipio": {
                "id": municipio["id"],
                "nombre": municipio["nombre"],
                "provincia": municipio["provincia__nombre"],
            },
            **detalle,
        }
    )


@api_view(["GET"])
def audio_municipio(request, municipio_id):
    """CU-12: la recomendacion del perfil leida en voz alta (MP3 de Amazon Polly)."""
    perfil_codigo = request.query_params.get("perfil", "productor")
    if not Perfil.objects.filter(codigo=perfil_codigo).exists():
        raise ErrorApi("perfil_invalido", "El perfil debe ser productor, ciudad u operador.")
    municipio = Municipio.objects.filter(id=municipio_id, activo=True).values("id", "nombre").first()
    if municipio is None:
        raise ErrorApi("no_encontrado", "No encontramos ese municipio.", 404)

    _, fecha_real = _fechas(request)
    detalle = servicios.detalle_municipio_datos(municipio_id, fecha_real, perfil_codigo)
    if detalle is None:
        raise ErrorApi("sin_datos", "Todavía no hay datos de riesgo para este municipio.", 404)

    texto = audio.texto_para_voz(municipio["nombre"], detalle)
    clave = f"audio:{municipio_id}:{fecha_real}:{perfil_codigo}"
    try:
        contenido = audio.sintetizar(texto, clave)
    except audio.AudioNoDisponible:
        raise ErrorApi(
            "audio_no_disponible", "No pudimos generar el audio ahora. Intenta de nuevo en un momento.", 503
        ) from None
    respuesta = HttpResponse(contenido, content_type="audio/mpeg")
    respuesta["Cache-Control"] = "public, max-age=3600"
    return respuesta


@api_view(["GET"])
def pronostico_ultimo(request):
    """CU-03: resumen del ultimo pronostico diario (Lambda -> SageMaker -> S3)."""
    try:
        resumen = pronostico.ultimo_pronostico()
    except pronostico.PronosticoNoDisponible:
        raise ErrorApi("pronostico_no_disponible", "No pudimos consultar el pronóstico ahora.", 503) from None
    if resumen is None:
        raise ErrorApi("sin_datos", "Todavía no hay un pronóstico diario generado.", 404)
    return Response(resumen)
