"""Consultas de riesgo para la API. El nivel, la fecha y los textos ya vienen resueltos por la BD
(triggers, funciones y vistas): aqui solo se leen."""

import json

from django.core.cache import cache
from django.db import connection
from django.db.models import Case, IntegerField, Value, When

from apps.riesgo.models import PrediccionRiesgo, Recomendacion, RecomendacionAccion, VFactoresTexto
from apps.territorio.models import ClimaDiario
from common.zona import LA_PAZ

CACHE_SEGUNDOS = 600  # 10 minutos
SIMPLIFICAR_GRADOS = 0.005  # unos 500 m: el mapa no necesita mas detalle


def fecha_disponible(fecha):
    """Ultima fecha con prediccion hasta `fecha` (fn_fecha_disponible), o None si no hay ninguna."""
    with connection.cursor() as cur:
        cur.execute("SELECT fn_fecha_disponible(%s)", [fecha])
        return cur.fetchone()[0]


def fechas_con_datos():
    with connection.cursor() as cur:
        cur.execute("SELECT DISTINCT fecha_objetivo FROM prediccion_riesgo ORDER BY 1")
        return [f for (f,) in cur.fetchall()]


def mapa_geojson(fecha_real):
    """FeatureCollection de v_mapa_riesgo para una fecha, con geometria simplificada. Cacheado 10 min."""
    clave = f"mapa_riesgo:{fecha_real}"
    datos = cache.get(clave)
    if datos is not None:
        return datos
    with connection.cursor() as cur:
        cur.execute(
            "SELECT municipio_id, municipio, provincia, probabilidad, nivel, nivel_nombre, color_hex, "
            "tipo_riesgo, datos_parciales, actualizado_en, "
            "ST_AsGeoJSON(ST_Multi(ST_SimplifyPreserveTopology(geom, %s)), 4) "  # siempre MultiPolygon
            "FROM v_mapa_riesgo WHERE fecha_objetivo = %s ORDER BY municipio_id",
            [SIMPLIFICAR_GRADOS, fecha_real],
        )
        filas = cur.fetchall()
    features = [
        {
            "type": "Feature",
            "id": f[0],
            "geometry": json.loads(f[10]),
            "properties": {
                "municipio_id": f[0],
                "municipio": f[1],
                "provincia": f[2],
                "probabilidad": float(f[3]),
                "nivel": f[4],
                "nivel_nombre": f[5],
                "color_hex": f[6],
                "tipo_riesgo": f[7],
                "datos_parciales": f[8],
            },
        }
        for f in filas
    ]
    actualizado = max((f[9] for f in filas), default=None)
    datos = {
        "type": "FeatureCollection",
        "features": features,
        "actualizado_en": actualizado.astimezone(LA_PAZ).isoformat() if actualizado else None,
    }
    cache.set(clave, datos, CACHE_SEGUNDOS)
    return datos


def _num(valor):
    return None if valor is None else float(valor)


def detalle_municipio_datos(municipio_id, fecha_real, perfil_codigo):
    """Carga desde BD riesgo, factores, recomendacion del perfil y clima para una fecha ya resuelta."""
    pred = (
        PrediccionRiesgo.objects.select_related("nivel_riesgo")
        .filter(municipio_id=municipio_id, fecha_objetivo=fecha_real)
        .first()
    )
    if pred is None:
        return None

    factores = [
        {
            "orden": f.orden,
            "variable": f.variable_codigo,
            "texto": f.texto,
            "valor": float(f.valor),
            "contribucion": float(f.contribucion),
        }
        for f in VFactoresTexto.objects.filter(prediccion_id=pred.id).order_by("orden")
    ]

    recomendacion = None
    rec = Recomendacion.objects.filter(prediccion_id=pred.id, perfil_id=perfil_codigo).first()
    if rec:
        acciones = RecomendacionAccion.objects.filter(recomendacion_id=rec.id).order_by("orden")
        recomendacion = {
            "perfil": perfil_codigo,
            "titular": rec.titular,
            "origen": rec.origen,
            "acciones": [a.texto for a in acciones],
        }

    # Clima de la fecha: se prefiere el observado; si no, el pronostico mas reciente
    clima = (
        ClimaDiario.objects.filter(municipio_id=municipio_id, fecha=fecha_real)
        .annotate(orden_tipo=Case(When(tipo="observado", then=Value(0)), default=Value(1), output_field=IntegerField()))
        .order_by("orden_tipo", "-emitido_en")
        .first()
    )

    return {
        "riesgo": {
            "probabilidad": float(pred.probabilidad),
            "nivel": pred.nivel_riesgo.codigo,
            "nivel_nombre": pred.nivel_riesgo.nombre,
            "color_hex": pred.nivel_riesgo.color_hex,
            "tipo_riesgo": pred.tipo_riesgo,
            "datos_parciales": pred.datos_parciales,
        },
        "factores": factores,
        "recomendacion": recomendacion,
        "clima": None
        if clima is None
        else {
            "tipo": clima.tipo,
            "temp_max_c": _num(clima.temp_max_c),
            "humedad_min_pct": _num(clima.humedad_min_pct),
            "viento_max_kmh": _num(clima.viento_max_kmh),
            "viento_dir_grados": clima.viento_dir_grados,
            "precipitacion_mm": _num(clima.precipitacion_mm),
        },
    }
