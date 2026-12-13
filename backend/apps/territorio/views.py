from rest_framework.decorators import api_view
from rest_framework.response import Response

from apps.territorio import servicios
from apps.territorio.models import Municipio
from common.errores import parsear_fecha
from common.zona import manana


@api_view(["GET"])
def lista_municipios(request):
    """CU-02: lista liviana para el buscador (sin geometria)."""
    filas = Municipio.objects.filter(activo=True).order_by("nombre").values("id", "nombre", "provincia__nombre")
    return Response([{"id": f["id"], "nombre": f["nombre"], "provincia": f["provincia__nombre"]} for f in filas])


@api_view(["GET"])
def focos_fecha(request):
    """CU-06: focos reales de una fecha como GeoJSON de puntos."""
    texto = request.query_params.get("fecha")
    fecha = parsear_fecha(texto) if texto else manana()
    return Response(servicios.focos_geojson(fecha))
