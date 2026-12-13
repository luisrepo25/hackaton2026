"""CU-03 / CU-07: inferencia con los dos modelos combinados (propagacion e inicio).

Una misma funcion sirve para tres usos:
  1. Biblioteca:    predecir(filas) -> lista de dicts, uno por municipio.
  2. Linea de comandos (replay del CU-06, sin AWS):
        ml\\.venv\\Scripts\\python ml\\inferencia.py --desde 2024-09-01 --hasta 2024-09-30 --salida data/dataset/predicciones.json
  3. Script de inferencia del endpoint serverless de SageMaker (un solo endpoint con los dos
     modelos): model_fn, input_fn, predict_fn y output_fn siguen el contrato de los contenedores
     de SageMaker. El contenedor necesita xgboost, shap y pandas, y los dos .json en model_dir.

Regla: si el municipio tuvo focos en d-2..d (focos_3d > 0) el riesgo es de 'propagacion'; si no, de
'inicio'. Cada tipo usa su modelo. Las contribuciones son valores SHAP (en escala de log-odds); las
tres variables de estacionalidad (mes, doy_sin, doy_cos) se suman en `mes` para explicar en palabras.

Entrada: filas del dia d con municipio_id y las variables del modelo (ver VARIABLES).
Salida por municipio: municipio_id, tipo_riesgo, probabilidad (del dia d+1) y 3 factores.
"""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

DIR_MODELOS = Path(__file__).resolve().parent / "artefactos"
RAIZ = Path(__file__).resolve().parent.parent

VARIABLES = ["focos_1d", "focos_3d", "focos_7d", "dias_sin_lluvia", "precip_30d_mm", "mes", "doy_sin", "doy_cos",
             "temp_max_c", "humedad_min_pct", "viento_max_kmh", "viento_dir_grados", "precipitacion_mm",
             "tasa_historica_fuego"]
TIPOS = ("propagacion", "inicio")
ESTACIONALES = ("mes", "doy_sin", "doy_cos")     # se explican juntas como "mes"


def cargar_modelos(directorio=None):
    import shap
    import xgboost as xgb
    directorio = Path(directorio or DIR_MODELOS)
    modelos = {}
    for tipo in TIPOS:
        m = xgb.XGBClassifier()
        m.load_model(directorio / f"{tipo}.json")
        modelos[tipo] = (m, shap.TreeExplainer(m))
    return modelos


def tipo_de(filas):
    return np.where(filas["focos_3d"].to_numpy() > 0, "propagacion", "inicio")


def _factores(fila, contribuciones):
    """Top 3 por valor absoluto, con las variables de estacionalidad sumadas en `mes`."""
    agrupado = {}
    for variable, c in zip(VARIABLES, contribuciones):
        clave = "mes" if variable in ESTACIONALES else variable
        agrupado[clave] = agrupado.get(clave, 0.0) + float(c)
    top = sorted(agrupado.items(), key=lambda kv: -abs(kv[1]))[:3]
    return [{"orden": i, "variable_codigo": v, "valor": float(fila[v]), "contribucion": round(c, 5)}
            for i, (v, c) in enumerate(top, 1)]


def predecir(filas, modelos=None):
    """filas: DataFrame con municipio_id y VARIABLES. Devuelve una lista de dicts (uno por fila)."""
    modelos = modelos or cargar_modelos()
    filas = filas.reset_index(drop=True)
    tipos = tipo_de(filas)
    resultado = [None] * len(filas)
    for tipo in TIPOS:
        idx = np.flatnonzero(tipos == tipo)
        if idx.size == 0:
            continue
        sub = filas.iloc[idx]
        modelo, explicador = modelos[tipo]
        prob = modelo.predict_proba(sub[VARIABLES])[:, 1]
        shap_vals = explicador.shap_values(sub[VARIABLES])
        for k, i in enumerate(idx):
            fila = filas.iloc[i]
            resultado[i] = {
                "municipio_id": int(fila["municipio_id"]),
                "tipo_riesgo": tipo,
                "probabilidad": round(float(prob[k]), 4),
                "factores": _factores(fila, shap_vals[k]),
            }
    return resultado


# --- Contrato de SageMaker -------------------------------------------------------------------
def model_fn(model_dir):
    return cargar_modelos(model_dir)


def input_fn(request_body, content_type="application/json"):
    if content_type != "application/json":
        raise ValueError(f"Tipo de contenido no soportado: {content_type}")
    cuerpo = json.loads(request_body)
    return pd.DataFrame(cuerpo["filas"] if isinstance(cuerpo, dict) else cuerpo)


def predict_fn(datos, modelos):
    return predecir(datos, modelos)


def output_fn(prediccion, accept="application/json"):
    return json.dumps({"predicciones": prediccion}), "application/json"


# --- Linea de comandos: replay con datos reales -------------------------------------------------
def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--desde", required=True, help="primer fecha_objetivo (AAAA-MM-DD)")
    ap.add_argument("--hasta", required=True, help="ultima fecha_objetivo (AAAA-MM-DD)")
    ap.add_argument("--salida", required=True)
    ap.add_argument("--dataset", default=str(RAIZ / "data" / "dataset" / "dataset.parquet"))
    a = ap.parse_args()

    df = pd.read_parquet(a.dataset)
    desde, hasta = pd.Timestamp(a.desde), pd.Timestamp(a.hasta)
    # El modelo usa las variables del dia d para predecir d+1 (fecha_objetivo)
    dia = df[(df["fecha"] >= desde - pd.Timedelta(days=1)) & (df["fecha"] <= hasta - pd.Timedelta(days=1))].copy()
    if dia.empty:
        raise SystemExit("El dataset no tiene filas para ese rango")
    preds = predecir(dia)
    for fila, p in zip(dia.itertuples(index=False), preds):
        p["fecha_objetivo"] = (fila.fecha + pd.Timedelta(days=1)).date().isoformat()
    metricas = {t: json.loads((DIR_MODELOS / f"{t}_metricas.json").read_text(encoding="utf-8")) for t in TIPOS
                if (DIR_MODELOS / f"{t}_metricas.json").exists()}
    Path(a.salida).parent.mkdir(parents=True, exist_ok=True)
    Path(a.salida).write_text(json.dumps({"predicciones": preds, "metricas": {
        t: {k: m[k] for k in ("auc_prueba", "umbrales", "regla_simple", "arboles")} for t, m in metricas.items()}},
        ensure_ascii=False), encoding="utf-8")
    por_tipo = pd.Series([p["tipo_riesgo"] for p in preds]).value_counts().to_dict()
    print(f"{len(preds)} predicciones ({a.desde} a {a.hasta}) -> {a.salida}  |  por tipo: {por_tipo}")


if __name__ == "__main__":
    main()
