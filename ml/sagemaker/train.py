"""CU-07: entrenamiento en SageMaker (script mode, contenedor XGBoost 1.7-1).

Entrena los dos modelos (propagacion e inicio) con las mismas variables, los mismos cortes de fecha
y los mismos hiperparametros que ml/entrenar_local.py. Los cortes ya vienen en la columna `particion`
del dataset: entrenamiento 2023, validacion 2024-01..06 (solo para parar a tiempo), prueba 2024-07..12.

Lee:     /opt/ml/input/data/train/dataset.parquet
Escribe: /opt/ml/model/propagacion.json, inicio.json y meta.json (arboles usados y metricas)
"""

import json
import os
from pathlib import Path

import pandas as pd
import xgboost as xgb
from sklearn.metrics import roc_auc_score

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
MODELOS = (("propagacion", "etiqueta"), ("inicio", "inicio"))


def entrenar(df, columna):
    sub = df[df[columna].notna()].copy()
    sub[columna] = sub[columna].astype(int)
    tr, va, te = (sub[sub["particion"] == p] for p in ("entrenamiento", "validacion", "prueba"))
    modelo = xgb.XGBClassifier(
        n_estimators=600,
        learning_rate=0.05,
        max_depth=5,
        min_child_weight=5,
        subsample=0.8,
        colsample_bytree=0.8,
        reg_lambda=2.0,
        tree_method="hist",
        eval_metric="auc",
        early_stopping_rounds=40,
        random_state=42,
        n_jobs=2,
    )
    modelo.fit(tr[VARIABLES], tr[columna], eval_set=[(va[VARIABLES], va[columna])], verbose=False)
    auc_prueba = float(roc_auc_score(te[columna], modelo.predict_proba(te[VARIABLES])[:, 1]))
    meta = {
        "best_iteration": int(modelo.best_iteration),
        "arboles": int(modelo.best_iteration) + 1,
        "auc_validacion": round(float(modelo.best_score), 4),
        "auc_prueba": round(auc_prueba, 4),
        "filas": {"entrenamiento": len(tr), "validacion": len(va), "prueba": len(te)},
    }
    return modelo, meta


def main():
    canal = Path(os.environ.get("SM_CHANNEL_TRAIN", "/opt/ml/input/data/train"))
    destino = Path(os.environ.get("SM_MODEL_DIR", "/opt/ml/model"))
    destino.mkdir(parents=True, exist_ok=True)
    archivos = sorted(canal.glob("*.parquet"))
    if not archivos:
        raise FileNotFoundError(f"No hay .parquet en {canal}")
    df = pd.read_parquet(archivos[0])
    print(f"xgboost {xgb.__version__} | dataset {archivos[0].name}: {len(df):,} filas", flush=True)

    meta = {"xgboost": xgb.__version__, "variables": VARIABLES}
    for tipo, columna in MODELOS:
        modelo, m = entrenar(df, columna)
        modelo.save_model(str(destino / f"{tipo}.json"))
        meta[tipo] = m
        print(
            f"[{tipo}] arboles={m['arboles']} auc_validacion={m['auc_validacion']} auc_prueba={m['auc_prueba']} "
            f"filas={m['filas']}",
            flush=True,
        )
    (destino / "meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
