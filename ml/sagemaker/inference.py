"""CU-03 / CU-07: inferencia del endpoint serverless de SageMaker (un solo endpoint, dos modelos).

Misma logica que ml/inferencia.py: si el municipio tuvo focos en d-2..d (focos_3d > 0) el riesgo es de
'propagacion'; si no, de 'inicio'. Cada tipo usa su modelo. Devuelve por municipio: municipio_id,
tipo_riesgo, probabilidad (del dia d+1) y las 3 contribuciones SHAP principales.

Diferencia con ml/inferencia.py: los SHAP se calculan con `pred_contribs=True` de XGBoost (los mismos
valores que shap.TreeExplainer), asi el contenedor no necesita la libreria `shap`.

Peticion:  POST application/json  {"filas": [{"municipio_id": 1, "focos_1d": 0, ..., "tasa_historica_fuego": 12.3}]}
Respuesta: {"predicciones": [{"municipio_id", "tipo_riesgo", "probabilidad", "factores": [...]}]}
"""

import json
import os

import numpy as np
import pandas as pd
import xgboost as xgb

VARIABLES = [
    "focos_1d",
    "focos_3d",
    "focos_7d",
    "dias_sin_lluvia",
    "precip_30d_mm",
    "mes",
    "doy_sin",
    "doy_cos",
    "temp_max_c",
    "humedad_min_pct",
    "viento_max_kmh",
    "viento_dir_grados",
    "precipitacion_mm",
    "tasa_historica_fuego",
]
TIPOS = ("propagacion", "inicio")
ESTACIONALES = ("mes", "doy_sin", "doy_cos")  # se explican juntas como "mes"


def model_fn(model_dir):
    """Carga los dos modelos y cuantos arboles usar en cada uno (los que dejo el entrenamiento al parar)."""
    ruta_meta = os.path.join(model_dir, "meta.json")
    meta = json.load(open(ruta_meta, encoding="utf-8")) if os.path.exists(ruta_meta) else {}
    modelos = {}
    for tipo in TIPOS:
        bst = xgb.Booster()
        bst.load_model(os.path.join(model_dir, f"{tipo}.json"))
        mejor = meta.get(tipo, {}).get("best_iteration")
        if mejor is None and bst.attr("best_iteration") is not None:
            mejor = int(bst.attr("best_iteration"))
        modelos[tipo] = (bst, (0, int(mejor) + 1) if mejor is not None else (0, 0))
    return modelos


def input_fn(request_body, content_type="application/json"):
    if content_type != "application/json":
        raise ValueError(f"Tipo de contenido no soportado: {content_type}. Usa application/json.")
    cuerpo = json.loads(request_body)
    filas = cuerpo["filas"] if isinstance(cuerpo, dict) else cuerpo
    df = pd.DataFrame(filas)
    faltan = [c for c in ["municipio_id", *VARIABLES] if c not in df.columns]
    if faltan:
        raise ValueError(f"Faltan columnas: {faltan}")
    return df


def _factores(fila, contribuciones):
    agrupado = {}
    for variable, c in zip(VARIABLES, contribuciones):
        clave = "mes" if variable in ESTACIONALES else variable
        agrupado[clave] = agrupado.get(clave, 0.0) + float(c)
    top = sorted(agrupado.items(), key=lambda kv: -abs(kv[1]))[:3]
    return [
        {"orden": i, "variable_codigo": v, "valor": float(fila[v]), "contribucion": round(c, 5)}
        for i, (v, c) in enumerate(top, 1)
    ]


def predict_fn(datos, modelos):
    datos = datos.reset_index(drop=True)
    tipos = np.where(datos["focos_3d"].to_numpy() > 0, "propagacion", "inicio")
    resultado = [None] * len(datos)
    for tipo in TIPOS:
        idx = np.flatnonzero(tipos == tipo)
        if idx.size == 0:
            continue
        sub = datos.iloc[idx]
        bst, rango = modelos[tipo]
        dm = xgb.DMatrix(sub[VARIABLES].astype(float))
        prob = bst.predict(dm, iteration_range=rango)
        contrib = bst.predict(dm, pred_contribs=True, iteration_range=rango)[:, :-1]  # la ultima columna es el sesgo
        for k, i in enumerate(idx):
            resultado[i] = {
                "municipio_id": int(datos.iloc[i]["municipio_id"]),
                "tipo_riesgo": tipo,
                "probabilidad": round(float(prob[k]), 4),
                "factores": _factores(datos.iloc[i], contrib[k]),
            }
    return resultado


def output_fn(prediccion, accept="application/json"):
    return json.dumps({"predicciones": prediccion}), "application/json"
