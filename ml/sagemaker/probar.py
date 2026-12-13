"""Prueba el endpoint con 3 filas de septiembre de 2024 y las compara con la inferencia local (ml/inferencia.py).

    ml\\.venv\\Scripts\\python ml\\sagemaker\\probar.py

Los modelos del endpoint se entrenaron en SageMaker (xgboost 1.7) y los locales con xgboost 3.x, asi que se
espera una diferencia pequena en las probabilidades; el tipo de riesgo debe coincidir.
"""

import json
import sys
from pathlib import Path

import boto3
import pandas as pd

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "ml"))
import inferencia as local  # noqa: E402

ENDPOINT = "alerta-chaqueo-riesgo"
DIA = "2024-09-14"  # variables del dia d; la prediccion es para el 15 de septiembre


def elegir_filas(dia):
    """Una de propagacion con muchos focos (San Ignacio), una de inicio y otra de propagacion con pocos focos."""
    prop = dia[dia["focos_3d"] > 0]
    ini = dia[dia["focos_3d"] == 0]
    san_ignacio = prop[prop["municipio_id"] == 46]
    a = san_ignacio if not san_ignacio.empty else prop.nlargest(1, "focos_7d")
    b = ini.iloc[[len(ini) // 2]]
    c = prop.nsmallest(1, "focos_7d")
    return pd.concat([a, b, c]).drop_duplicates("municipio_id").head(3).reset_index(drop=True)


def main():
    df = pd.read_parquet(RAIZ / "data" / "dataset" / "dataset.parquet")
    filas = elegir_filas(df[df["fecha"] == DIA])
    columnas = ["municipio_id", *local.VARIABLES]
    cuerpo = json.dumps({"filas": json.loads(filas[columnas].to_json(orient="records"))})

    s = boto3.Session(profile_name="alerta", region_name="us-east-1")
    r = s.client("sagemaker-runtime").invoke_endpoint(
        EndpointName=ENDPOINT, ContentType="application/json", Accept="application/json", Body=cuerpo
    )
    nube = json.loads(r["Body"].read())["predicciones"]
    aqui = local.predecir(filas)

    print(f"Endpoint {ENDPOINT} | variables del {DIA} (prediccion para el dia siguiente)\n")
    for f, a, n in zip(filas.itertuples(), aqui, nube):
        print(f"municipio {a['municipio_id']}  focos_3d={f.focos_3d:g}")
        print(
            f"  tipo_riesgo   local={a['tipo_riesgo']:<11} nube={n['tipo_riesgo']:<11} "
            f"{'OK' if a['tipo_riesgo'] == n['tipo_riesgo'] else 'DIFERENTE'}"
        )
        print(
            f"  probabilidad  local={a['probabilidad']:.4f}  nube={n['probabilidad']:.4f}  "
            f"dif={abs(a['probabilidad'] - n['probabilidad']):.4f}"
        )
        for fa, fn in zip(a["factores"], n["factores"]):
            print(
                f"    {fa['variable_codigo']:<20} local={fa['contribucion']:+.3f}   "
                f"{fn['variable_codigo']:<20} nube={fn['contribucion']:+.3f}"
            )
        print()


if __name__ == "__main__":
    main()
