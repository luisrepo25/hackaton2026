"""Vista SSE para el copiloto (CU-05)."""

from django.http import StreamingHttpResponse
from rest_framework.decorators import api_view

from apps.copiloto import servicio
from apps.riesgo import servicios as riesgo_servicios
from apps.riesgo.models import Perfil
from apps.territorio.models import Municipio
from common.errores import ErrorApi, parsear_fecha
from common.zona import manana


def _ip_cliente(request) -> str:
    reenviada = request.META.get("HTTP_X_FORWARDED_FOR", "")
    if reenviada:
        return reenviada.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR", "")


@api_view(["POST"])
def consultar_copiloto(request):
    """CU-05: responde preguntas sobre el riesgo de un municipio en streaming SSE."""
    datos = request.data if isinstance(request.data, dict) else {}

    pregunta = str(datos.get("pregunta", "")).strip()
    if not pregunta or len(pregunta) > 1000:
        raise ErrorApi("pregunta_invalida", "Escribe una pregunta de hasta 1000 caracteres.")

    perfil_codigo = datos.get("perfil") or "productor"
    perfil = Perfil.objects.filter(codigo=perfil_codigo).first()
    if perfil is None:
        raise ErrorApi("perfil_invalido", "El perfil debe ser productor, ciudad u operador.")

    try:
        municipio_id = int(datos.get("municipio_id"))
    except (TypeError, ValueError):
        raise ErrorApi("municipio_invalido", "El municipio seleccionado no es válido.") from None

    municipio = (
        Municipio.objects.filter(id=municipio_id, activo=True).values("id", "nombre", "provincia__nombre").first()
    )
    if municipio is None:
        raise ErrorApi("no_encontrado", "No encontramos ese municipio.", 404)

    fecha_txt = datos.get("fecha")
    fecha = parsear_fecha(str(fecha_txt)) if fecha_txt else manana()
    fecha_real = riesgo_servicios.fecha_disponible(fecha)
    if fecha_real is None:
        raise ErrorApi("sin_datos", "Todavía no hay datos de riesgo para responder.", 404)

    detalle = riesgo_servicios.detalle_municipio_datos(municipio_id, fecha_real, perfil_codigo)
    if detalle is None:
        raise ErrorApi("sin_datos", "Todavía no hay datos de riesgo para ese municipio.", 404)

    cliente_hash = servicio.calcular_cliente_hash(_ip_cliente(request), request.META.get("HTTP_USER_AGENT", ""))
    if servicio.consultas_ultima_hora(cliente_hash) >= servicio.LIMITE_CONSULTAS_HORA:
        raise ErrorApi(
            "limite_consultas",
            "Hiciste muchas consultas seguidas. Intenta de nuevo en unos minutos.",
            429,
        )

    municipio_info = {
        "id": municipio["id"],
        "nombre": municipio["nombre"],
        "provincia": municipio["provincia__nombre"],
    }
    resp = StreamingHttpResponse(
        servicio.stream_copiloto(
            cliente_hash=cliente_hash,
            municipio=municipio_info,
            perfil_codigo=perfil.codigo,
            perfil_nombre=perfil.nombre,
            fecha_real=fecha_real,
            es_respaldo=fecha_real != fecha,
            detalle=detalle,
            pregunta=pregunta,
        ),
        content_type="text/event-stream",
    )
    resp["Cache-Control"] = "no-cache"
    resp["X-Accel-Buffering"] = "no"
    return resp
