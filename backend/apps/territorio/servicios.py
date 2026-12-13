"""Consultas territoriales para la API."""

from django.core.cache import cache
from django.db import connection

CACHE_SEGUNDOS = 600  # 10 minutos


def focos_geojson(fecha):
    """FeatureCollection de puntos de foco_calor para una fecha_local. Cacheado 10 min."""
    clave = f"focos:{fecha}"
    datos = cache.get(clave)
    if datos is not None:
        return datos
    with connection.cursor() as cur:
        cur.execute(
            "SELECT round(ST_X(geom)::numeric, 4), round(ST_Y(geom)::numeric, 4), "
            "municipio_id, confianza, frp_mw "
            "FROM foco_calor WHERE fecha_local = %s ORDER BY id",
            [fecha],
        )
        filas = cur.fetchall()
    features = [
        {
            "type": "Feature",
            "geometry": {"type": "Point", "coordinates": [float(lon), float(lat)]},
            "properties": {
                "municipio_id": mun_id,
                "confianza": conf,
                "frp_mw": None if frp is None else float(frp),
            },
        }
        for lon, lat, mun_id, conf, frp in filas
    ]
    datos = {
        "fecha": fecha.isoformat(),
        "type": "FeatureCollection",
        "total": len(features),
        "features": features,
    }
    cache.set(clave, datos, CACHE_SEGUNDOS)
    return datos
