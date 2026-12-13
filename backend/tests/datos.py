"""Datos minimos de prueba, insertados con SQL (el nivel de riesgo lo asigna el trigger de la BD)."""

from django.db import connection

CUADRADO = "ST_GeomFromText('MULTIPOLYGON(((%s %s, %s %s, %s %s, %s %s, %s %s)))', 4326)"


def _cuadrado(x, y, lado=0.5):
    return CUADRADO % (x, y, x + lado, y, x + lado, y + lado, x, y + lado, x, y)


def crear_base():
    """Dos municipios, un modelo y una ejecucion. Devuelve (id_a, id_b, ejecucion_id)."""
    with connection.cursor() as cur:
        cur.execute("INSERT INTO provincia (codigo_ine, nombre) VALUES ('9001', 'Provincia Uno') RETURNING id")
        prov = cur.fetchone()[0]
        ids = []
        for codigo, nombre, x in (("9001001", "Alfa", -63.0), ("9001002", "Beta", -62.0)):
            cur.execute(
                f"INSERT INTO municipio (codigo_ine, nombre, provincia_id, geom) "
                f"VALUES (%s, %s, %s, {_cuadrado(x, -17.0)}) RETURNING id",
                [codigo, nombre, prov],
            )
            ids.append(cur.fetchone()[0])
        cur.execute(
            "INSERT INTO modelo_version (nombre, endpoint_sagemaker, artefacto_s3, entrenado_desde, "
            "entrenado_hasta) VALUES ('prueba', 'x', 's3://x', '2023-01-01', '2023-12-31') RETURNING id"
        )
        modelo = cur.fetchone()[0]
        cur.execute(
            "INSERT INTO ejecucion_pipeline (fecha_objetivo, tipo, estado, modelo_version_id) "
            "VALUES ('2024-09-10', 'replay', 'exitosa', %s) RETURNING id",
            [modelo],
        )
        return ids[0], ids[1], cur.fetchone()[0]


def crear_prediccion(municipio_id, ejecucion_id, fecha, probabilidad, tipo="propagacion"):
    """Prediccion con 3 factores y recomendacion (con 2 acciones) para el perfil productor."""
    with connection.cursor() as cur:
        cur.execute(
            "INSERT INTO prediccion_riesgo (municipio_id, fecha_objetivo, ejecucion_id, probabilidad, tipo_riesgo) "
            "VALUES (%s, %s, %s, %s, %s) RETURNING id",
            [municipio_id, fecha, ejecucion_id, probabilidad, tipo],
        )
        pid = cur.fetchone()[0]
        for orden, (variable, valor, contrib) in enumerate(
            [("focos_3d", 12, 0.9), ("viento_max_kmh", 31.5, 0.4), ("humedad_min_pct", 22, 0.2)], 1
        ):
            cur.execute(
                "INSERT INTO prediccion_factor VALUES (%s, %s, %s, %s, %s)", [pid, orden, variable, valor, contrib]
            )
        cur.execute(
            "INSERT INTO recomendacion (prediccion_id, perfil_codigo, titular, origen) "
            "VALUES (%s, 'productor', 'No quemes hoy', 'plantilla') RETURNING id",
            [pid],
        )
        rid = cur.fetchone()[0]
        for orden, texto in enumerate(["Avisa a tus vecinos", "Ten agua a mano"], 1):
            cur.execute("INSERT INTO recomendacion_accion VALUES (%s, %s, %s)", [rid, orden, texto])
        return pid


def crear_clima(municipio_id, fecha, tipo="observado"):
    with connection.cursor() as cur:
        cur.execute(
            "INSERT INTO clima_diario (municipio_id, fecha, tipo, emitido_en, temp_max_c, humedad_min_pct, "
            "viento_max_kmh, viento_dir_grados, precipitacion_mm) VALUES (%s, %s, %s, %s, 34.2, 25, 30.5, 180, 0)",
            [municipio_id, fecha, tipo, fecha],
        )
