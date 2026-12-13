"""CU-03 / CU-06: importa predicciones generadas por ml/inferencia.py (replay con datos reales).

Uso (el archivo se pasa por entrada estandar porque el contenedor no ve la carpeta data/):
    docker compose --profile backend run --rm -T web python manage.py importar_replay - < data/dataset/predicciones_sep2024.json

Es el mismo contrato que tendra POST /internal/import: upsert idempotente por
(municipio_id, fecha_objetivo), todo dentro de una transaccion. Reemplaza las filas del
modelo `demo-sintetico` y vuelve a escribir sus factores, recomendaciones y resumenes.
El nivel lo asigna el trigger de la BD segun el tipo de riesgo.
"""

import json
import sys

from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction

from apps.riesgo.plantillas import reescribir_recomendaciones, reescribir_resumenes


class Command(BaseCommand):
    help = "Importa predicciones reales (JSON de ml/inferencia.py) y reemplaza las de demo-sintetico."

    def add_arguments(self, parser):
        parser.add_argument("archivo", help="ruta del JSON, o - para leerlo de la entrada estandar")
        parser.add_argument("--modelo", default="xgboost-combinado-v1", help="nombre en modelo_version")

    def handle(self, *args, **o):
        bruto = sys.stdin.buffer.read() if o["archivo"] == "-" else open(o["archivo"], "rb").read()
        datos = json.loads(bruto.decode("utf-8"))
        preds = datos["predicciones"]
        metricas = datos.get("metricas", {})
        if not preds:
            raise CommandError("El archivo no trae predicciones")
        fechas = sorted({p["fecha_objetivo"] for p in preds})

        prop = metricas.get("propagacion", {})
        recall_050 = next((u["recall"] for u in prop.get("umbrales", []) if u["umbral"] == 0.5), None)

        with transaction.atomic(), connection.cursor() as cur:
            # El modelo queda inactivo hasta que se despliegue en SageMaker y lo use el pipeline diario.
            cur.execute(
                "INSERT INTO modelo_version (nombre, endpoint_sagemaker, artefacto_s3, entrenado_desde, "
                "entrenado_hasta, auc, recall_alto, metricas, activo) "
                "VALUES (%s, 'pendiente-despliegue', 'local://ml/artefactos', '2023-01-01', '2023-12-31', %s, %s, %s, false) "
                "ON CONFLICT (nombre) DO UPDATE SET auc = EXCLUDED.auc, recall_alto = EXCLUDED.recall_alto, "
                "metricas = EXCLUDED.metricas RETURNING id",
                [o["modelo"], prop.get("auc_prueba"), recall_050, json.dumps(metricas)],
            )
            modelo_id = cur.fetchone()[0]
            cur.execute(
                "SELECT id FROM ejecucion_pipeline WHERE modelo_version_id = %s AND tipo = 'replay' "
                "ORDER BY id LIMIT 1",
                [modelo_id],
            )
            fila = cur.fetchone()
            if fila:
                ejecucion_id = fila[0]
                cur.execute("UPDATE ejecucion_pipeline SET estado = 'exitosa' WHERE id = %s", [ejecucion_id])
            else:
                cur.execute(
                    "INSERT INTO ejecucion_pipeline (fecha_objetivo, tipo, estado, modelo_version_id) "
                    "VALUES (%s, 'replay', 'exitosa', %s) RETURNING id",
                    [fechas[0], modelo_id],
                )
                ejecucion_id = cur.fetchone()[0]

            cur.executemany(
                "INSERT INTO prediccion_riesgo (municipio_id, fecha_objetivo, ejecucion_id, probabilidad, tipo_riesgo) "
                "VALUES (%s, %s, %s, %s, %s) ON CONFLICT ON CONSTRAINT uq_prediccion DO UPDATE SET "
                "ejecucion_id = EXCLUDED.ejecucion_id, probabilidad = EXCLUDED.probabilidad, "
                "tipo_riesgo = EXCLUDED.tipo_riesgo, datos_parciales = false",
                [
                    (p["municipio_id"], p["fecha_objetivo"], ejecucion_id, p["probabilidad"], p["tipo_riesgo"])
                    for p in preds
                ],
            )

            cur.execute(
                "SELECT id, municipio_id, fecha_objetivo::text FROM prediccion_riesgo "
                "WHERE ejecucion_id = %s AND fecha_objetivo BETWEEN %s AND %s",
                [ejecucion_id, fechas[0], fechas[-1]],
            )
            id_de = {(m, f): pid for pid, m, f in cur.fetchall()}
            ids = list(id_de.values())

            cur.execute("DELETE FROM prediccion_factor WHERE prediccion_id = ANY(%s)", [ids])
            cur.executemany(
                "INSERT INTO prediccion_factor (prediccion_id, orden, variable_codigo, valor, contribucion) "
                "VALUES (%s, %s, %s, %s, %s)",
                [
                    (
                        id_de[(p["municipio_id"], p["fecha_objetivo"])],
                        f["orden"],
                        f["variable_codigo"],
                        f["valor"],
                        f["contribucion"],
                    )
                    for p in preds
                    for f in p["factores"]
                ],
            )

            reescribir_recomendaciones(cur, ids)
            reescribir_resumenes(cur, ejecucion_id)

            cur.execute(
                "SELECT count(*) FROM prediccion_riesgo p JOIN ejecucion_pipeline e ON e.id = p.ejecucion_id "
                "JOIN modelo_version mv ON mv.id = e.modelo_version_id "
                "WHERE mv.nombre = 'demo-sintetico' AND p.fecha_objetivo BETWEEN %s AND %s",
                [fechas[0], fechas[-1]],
            )
            demo_restante = cur.fetchone()[0]

        with connection.cursor() as cur:
            cur.execute("REFRESH MATERIALIZED VIEW CONCURRENTLY analitica.fact_riesgo_diario")
        self.stdout.write(
            self.style.SUCCESS(
                f"Importadas {len(preds)} predicciones ({fechas[0]} a {fechas[-1]}), modelo '{o['modelo']}'. "
                f"Quedan {demo_restante} de demo-sintetico en ese rango."
            )
        )
