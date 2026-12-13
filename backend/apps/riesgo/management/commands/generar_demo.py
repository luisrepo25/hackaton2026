"""CU-01 / CU-06: llena la BD con predicciones SINTETICAS de septiembre de 2024 para armar y probar el mapa.

- Usa el modelo `demo-sintetico` (activo=false) para distinguirlo del modelo real.
- La probabilidad sube con los focos REALES de los 3 dias previos (foco_calor) y con un pico
  en la segunda semana de septiembre, para que el mapa se vea creible.
- Todo es upsert por (municipio_id, fecha_objetivo): las predicciones reales del pipeline
  reemplazan estas filas (la importacion debe cambiar ejecucion_id y reescribir factores y
  recomendaciones). Correr el comando dos veces no duplica nada.
- El nivel lo asigna el trigger de la BD (trg_prediccion_nivel).
"""

import math
import random
from datetime import date, timedelta

from django.core.management.base import BaseCommand
from django.db import connection, transaction

from apps.riesgo.plantillas import reescribir_recomendaciones, reescribir_resumenes

MODELO = "demo-sintetico"


def probabilidad(focos_3d, dia, rng):
    """Mas focos reales previos y segunda semana de septiembre => mas riesgo."""
    por_focos = 0.70 * (1 - math.exp(-focos_3d / 12.0))
    pico = 0.12 * math.exp(-((dia.day - 11) ** 2) / (2 * 3.0**2))  # centrado el 11 de septiembre
    return min(0.97, max(0.01, 0.06 + por_focos + pico + rng.uniform(-0.03, 0.03)))


def factores(p, focos_3d, rng):
    """Los 3 factores que mas pesan, con valores coherentes con la probabilidad."""
    cand = {
        "focos_3d": (float(focos_3d), 0.9 * (1 - math.exp(-focos_3d / 12.0)) if focos_3d > 0 else 0.0),
        "humedad_min_pct": (round(75 - 50 * p + rng.uniform(-4, 4), 1), 0.55 * p + rng.uniform(0, 0.08)),
        "viento_max_kmh": (round(10 + 28 * p + rng.uniform(-3, 3), 1), 0.40 * p + rng.uniform(0, 0.08)),
        "dias_sin_lluvia": (float(int(4 + 26 * p)), 0.45 * p + rng.uniform(0, 0.08)),
        "temp_max_c": (round(24 + 11 * p + rng.uniform(-1.5, 1.5), 1), 0.30 * p + rng.uniform(0, 0.08)),
    }
    top = sorted(cand.items(), key=lambda kv: -kv[1][1])[:3]
    return [(orden, cod, v, round(c, 5)) for orden, (cod, (v, c)) in enumerate(top, 1)]


class Command(BaseCommand):
    help = "Genera predicciones sinteticas de septiembre de 2024 (modelo demo-sintetico) para probar el mapa."

    def add_arguments(self, parser):
        parser.add_argument("--desde", default="2024-09-01")
        parser.add_argument("--hasta", default="2024-09-30")
        parser.add_argument("--semilla", type=int, default=2024)
        parser.add_argument("--forzar", action="store_true", help="pisar predicciones reales con datos sinteticos")

    def handle(self, *args, **o):
        desde, hasta = date.fromisoformat(o["desde"]), date.fromisoformat(o["hasta"])
        dias = [desde + timedelta(days=i) for i in range((hasta - desde).days + 1)]
        with transaction.atomic(), connection.cursor() as cur:
            cur.execute("SELECT id FROM municipio WHERE activo ORDER BY id")
            municipios = [r[0] for r in cur.fetchall()]
            if not municipios:
                self.stderr.write("No hay municipios: carga primero db/carga/cargar_datos.sql")
                return
            cur.execute(
                "SELECT count(*) FROM prediccion_riesgo p JOIN ejecucion_pipeline e ON e.id = p.ejecucion_id "
                "JOIN modelo_version mv ON mv.id = e.modelo_version_id "
                "WHERE mv.nombre <> %s AND p.fecha_objetivo BETWEEN %s AND %s",
                [MODELO, desde, hasta],
            )
            reales = cur.fetchone()[0]
            if reales and not o["forzar"]:
                self.stderr.write(
                    f"Ya hay {reales} predicciones reales en ese rango: generar_demo las pisaria con "
                    "datos sinteticos. Usa --forzar si de verdad quieres hacerlo."
                )
                return
            cur.execute(
                "SELECT municipio_id, fecha_local, count(*) FROM foco_calor "
                "WHERE municipio_id IS NOT NULL AND fecha_local BETWEEN %s AND %s GROUP BY 1, 2",
                (desde - timedelta(days=3), hasta),
            )
            focos = {(m, f): n for m, f, n in cur.fetchall()}

            cur.execute(
                "INSERT INTO modelo_version (nombre, endpoint_sagemaker, artefacto_s3, entrenado_desde, "
                "entrenado_hasta, metricas, activo) VALUES (%s, 'demo', 's3://demo/sintetico', "
                "'2023-01-01', '2023-12-31', '{\"sintetico\": true}', false) "
                "ON CONFLICT (nombre) DO NOTHING",
                [MODELO],
            )
            cur.execute("SELECT id FROM modelo_version WHERE nombre = %s", [MODELO])
            modelo_id = cur.fetchone()[0]
            cur.execute(
                "SELECT id FROM ejecucion_pipeline WHERE modelo_version_id = %s AND tipo = 'replay' "
                "ORDER BY id LIMIT 1",
                [modelo_id],
            )
            fila = cur.fetchone()
            if fila:
                ejecucion_id = fila[0]
            else:
                cur.execute(
                    "INSERT INTO ejecucion_pipeline (fecha_objetivo, tipo, estado, modelo_version_id) "
                    "VALUES (%s, 'replay', 'exitosa', %s) RETURNING id",
                    [desde, modelo_id],
                )
                ejecucion_id = cur.fetchone()[0]

            # --- Predicciones (upsert; el trigger asigna nivel_riesgo_id) ---
            datos = []
            for dia in dias:
                for m in municipios:
                    f3 = sum(focos.get((m, dia - timedelta(days=k)), 0) for k in (1, 2, 3))
                    rng = random.Random(f"{o['semilla']}-{m}-{dia}")
                    datos.append((m, dia, ejecucion_id, round(probabilidad(f3, dia, rng), 4), f3))
            cur.executemany(
                "INSERT INTO prediccion_riesgo (municipio_id, fecha_objetivo, ejecucion_id, probabilidad) "
                "VALUES (%s, %s, %s, %s) ON CONFLICT ON CONSTRAINT uq_prediccion DO UPDATE SET "
                "ejecucion_id = EXCLUDED.ejecucion_id, probabilidad = EXCLUDED.probabilidad, datos_parciales = false",
                [d[:4] for d in datos],
            )
            cur.execute(
                "SELECT id, municipio_id, fecha_objetivo, probabilidad, "
                "(SELECT codigo FROM nivel_riesgo WHERE id = nivel_riesgo_id) "
                "FROM prediccion_riesgo WHERE ejecucion_id = %s AND fecha_objetivo BETWEEN %s AND %s",
                [ejecucion_id, desde, hasta],
            )
            preds = cur.fetchall()
            f3_de = {(d[0], d[1]): d[4] for d in datos}
            ids = [p[0] for p in preds]

            # --- Factores, recomendaciones y acciones: se reescriben completos ---
            cur.execute("DELETE FROM prediccion_factor WHERE prediccion_id = ANY(%s)", [ids])
            cur.execute("DELETE FROM recomendacion WHERE prediccion_id = ANY(%s)", [ids])  # borra acciones en cascada
            cur.executemany(
                "INSERT INTO prediccion_factor (prediccion_id, orden, variable_codigo, valor, contribucion) "
                "VALUES (%s, %s, %s, %s, %s)",
                [
                    (pid, orden, cod, valor, contrib)
                    for pid, m, dia, prob, _n in preds
                    for orden, cod, valor, contrib in factores(
                        float(prob), f3_de[(m, dia)], random.Random(f"f-{o['semilla']}-{m}-{dia}")
                    )
                ],
            )

            reescribir_recomendaciones(cur, ids)
            reescribir_resumenes(cur, ejecucion_id)

            cur.execute(
                "SELECT n.codigo, count(*) FROM prediccion_riesgo p JOIN nivel_riesgo n ON n.id = p.nivel_riesgo_id "
                "WHERE p.ejecucion_id = %s GROUP BY n.codigo, n.id ORDER BY n.id",
                [ejecucion_id],
            )
            niveles = dict(cur.fetchall())

        with connection.cursor() as cur:
            cur.execute("REFRESH MATERIALIZED VIEW CONCURRENTLY analitica.fact_riesgo_diario")
        self.stdout.write(
            self.style.SUCCESS(
                f"Demo listo: {len(preds)} predicciones ({desde} a {hasta}), modelo '{MODELO}'. Niveles: {niveles}"
            )
        )
