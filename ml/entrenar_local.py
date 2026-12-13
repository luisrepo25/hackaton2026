"""CU-07: entrena modelos XGBoost en el equipo local (sin AWS) con la division por tiempo de
data/dataset/dataset.parquet y muestra las metricas en la particion de prueba.

Uso:  ml\\.venv\\Scripts\\python ml\\entrenar_local.py

Dos modelos, misma division (entrenamiento 2023, validacion 2024-01..06, prueba 2024-07..12):
  1. completo: etiqueta = hay focos en el municipio el dia d+1.
     Regla de comparacion: "hubo fuego hoy" (focos_1d > 0).
  2. inicio de fuego (experimento): solo filas sin focos en d-2..d; etiqueta = hay focos en d+1.
     Regla de comparacion: "dias sin lluvia > 10".
La validacion solo sirve para parar el entrenamiento a tiempo; la prueba se evalua una vez.
No se usa scale_pos_weight, para que la probabilidad quede calibrada y los umbrales de
nivel_riesgo (0.25, 0.5, 0.75) signifiquen algo.
Salida: ml/artefactos/propagacion.json e inicio.json (fuera de git) y ml/resultados.md.
"""
import json
import os
from pathlib import Path

import numpy as np
import pandas as pd
import shap
import xgboost as xgb
from sklearn.metrics import precision_score, recall_score, roc_auc_score

RAIZ = Path(__file__).resolve().parent.parent
DATASET = RAIZ / "data" / "dataset" / "dataset.parquet"
SALIDA = Path(__file__).resolve().parent / "artefactos"
DB_URL = os.environ.get("DATABASE_URL", "postgresql://postgres:postgres@localhost:5434/alerta_chaqueo").replace(
    "postgis://", "postgresql://")

VARIABLES = ["focos_1d", "focos_3d", "focos_7d", "dias_sin_lluvia", "precip_30d_mm", "mes", "doy_sin", "doy_cos",
             "temp_max_c", "humedad_min_pct", "viento_max_kmh", "viento_dir_grados", "precipitacion_mm",
             "tasa_historica_fuego"]
UMBRALES = (0.25, 0.5, 0.75)
DIA_SHAP = pd.Timestamp("2024-09-15")


def nombres_municipios():
    try:
        import psycopg
        with psycopg.connect(DB_URL) as con, con.cursor() as cur:
            cur.execute("SELECT id, nombre FROM municipio")
            return dict(cur.fetchall())
    except Exception:
        return {}


def entrenar(tr, va, columna):
    modelo = xgb.XGBClassifier(
        n_estimators=600, learning_rate=0.05, max_depth=5, min_child_weight=5, subsample=0.8,
        colsample_bytree=0.8, reg_lambda=2.0, tree_method="hist", eval_metric="auc",
        early_stopping_rounds=40, random_state=42, n_jobs=4)
    modelo.fit(tr[VARIABLES], tr[columna], eval_set=[(va[VARIABLES], va[columna])], verbose=False)
    print(f"Arboles usados: {modelo.best_iteration + 1}  |  AUC de validacion: {modelo.best_score:.4f}")
    return modelo


def tabla_umbrales(y, p):
    filas = []
    for u in UMBRALES:
        pred = (p >= u).astype(int)
        filas.append({"umbral": u, "precision": round(precision_score(y, pred, zero_division=0), 4),
                      "recall": round(recall_score(y, pred, zero_division=0), 4),
                      "alertas": int(pred.sum()), "alertas_pct": round(pred.mean() * 100, 1)})
    return filas


def comparar(y, regla_binaria, puntaje, nombre_regla, auc_modelo):
    """Compara contra una regla simple: precision/recall de la regla y AUC de su variable."""
    pred = regla_binaria.astype(int)
    print(f"\n-- Regla simple: {nombre_regla} --")
    print(f"   precision={precision_score(y, pred, zero_division=0):.4f}  recall={recall_score(y, pred, zero_division=0):.4f}  "
          f"alertas={int(pred.sum())} ({pred.mean() * 100:.1f}%)")
    auc_regla = roc_auc_score(y, puntaje)
    print(f"   AUC usando solo esa variable: {auc_regla:.4f}   (modelo: {auc_modelo:.4f})")
    return {"precision": round(precision_score(y, pred, zero_division=0), 4),
            "recall": round(recall_score(y, pred, zero_division=0), 4), "auc_variable": round(auc_regla, 4)}


def importancia(modelo):
    imp = pd.Series(modelo.get_booster().get_score(importance_type="gain")).reindex(VARIABLES).fillna(0)
    imp = (imp / imp.sum() * 100).sort_values(ascending=False).round(1)
    print("\n== Importancia de variables (ganancia, % del total) ==")
    print(imp.to_string())
    return imp


def imprimir_shap(modelo, casos, titulo, nombres):
    sv = shap.TreeExplainer(modelo).shap_values(casos[VARIABLES])
    print(f"\n== SHAP: {titulo} ==")
    resumen = []
    for (_, fila), v in zip(casos.iterrows(), sv):
        cab = (f"{nombres.get(fila['municipio_id'], fila['municipio_id'])} {fila['fecha'].date()}  "
               f"prob={fila['prob']:.2f}  real={int(fila['y'])}  [{fila['caso']}]")
        print(f"\n{cab}")
        top = []
        for i in np.argsort(-np.abs(v))[:3]:
            print(f"   {VARIABLES[i]:<22} valor={fila[VARIABLES[i]]:>9.2f}   contribucion={v[i]:+.3f}")
            top.append((VARIABLES[i], float(fila[VARIABLES[i]]), float(v[i])))
        resumen.append((cab, top))
    return resumen


def evaluar(nombre, df, columna, regla, nombre_regla, elegir_casos, archivo):
    print(f"\n{'=' * 78}\n{nombre}\n{'=' * 78}")
    sub = df[df[columna].notna()].copy()
    sub[columna] = sub[columna].astype(int)
    tr, va, te = (sub[sub["particion"] == p] for p in ("entrenamiento", "validacion", "prueba"))
    print(f"Filas: entrenamiento={len(tr):,}  validacion={len(va):,}  prueba={len(te):,}")
    print("% etiqueta 1: " + "  ".join(f"{n}={d[columna].mean() * 100:.1f}%" for n, d in
                                       (("entrenamiento", tr), ("validacion", va), ("prueba", te))))
    modelo = entrenar(tr, va, columna)

    te = te.copy()
    te["prob"] = modelo.predict_proba(te[VARIABLES])[:, 1]
    y = te[columna].to_numpy()
    auc = roc_auc_score(y, te["prob"])
    print(f"\n== Conjunto de prueba (2024-07-01 a 2024-12-30), {len(te):,} filas ==")
    print(f"AUC: {auc:.4f}   (tasa base de etiqueta 1: {y.mean() * 100:.1f}%)")
    tabla = tabla_umbrales(y, te["prob"].to_numpy())
    print(pd.DataFrame(tabla).to_string(index=False))
    base = comparar(y, regla(te), te[nombre_regla[1]], nombre_regla[0], auc)
    imp = importancia(modelo)

    te["y"] = te[columna]
    casos = elegir_casos(te)
    casos_shap = imprimir_shap(modelo, casos, f"3 casos del {nombre.split(':')[0].lower()}, septiembre de 2024",
                               nombres_municipios())

    SALIDA.mkdir(exist_ok=True)
    modelo.save_model(SALIDA / f"{archivo}.json")
    resumen = {
        "nombre": nombre, "archivo": archivo, "filas": {"entrenamiento": len(tr), "validacion": len(va), "prueba": len(te)},
        "tasa_base_pct": {"entrenamiento": round(tr[columna].mean() * 100, 1), "validacion": round(va[columna].mean() * 100, 1),
                          "prueba": round(y.mean() * 100, 1)},
        "auc_validacion": round(float(modelo.best_score), 4), "auc_prueba": round(auc, 4), "umbrales": tabla,
        "regla_simple": {"nombre": nombre_regla[0], **base}, "importancia": imp.to_dict(),
        "arboles": modelo.best_iteration + 1, "variables": VARIABLES,
        "shap": [{"caso": c, "top3": t} for c, t in casos_shap]}
    (SALIDA / f"{archivo}_metricas.json").write_text(json.dumps(resumen, indent=2), encoding="utf-8")
    return resumen


def escribir_resultados(prop, ini):
    """ml/resultados.md: cifras para el README y el video."""
    def tabla_umb(r):
        s = "| Umbral | Precisión | Recall | Días-municipio con alerta |\n|---|---|---|---|\n"
        for u in r["umbrales"]:
            s += f"| {u['umbral']} | {u['precision']:.3f} | {u['recall']:.3f} | {u['alertas_pct']} % |\n"
        return s

    def top_imp(r, n=5):
        return "\n".join(f"- `{k}`: {v} %" for k, v in list(r["importancia"].items())[:n])

    def regla(r):
        g = r["regla_simple"]
        return (f"| {g['nombre']} | {g['precision']:.3f} | {g['recall']:.3f} | {g['auc_variable']:.3f} |")

    def shap_md(r):
        s = ""
        for c in r["shap"]:
            s += f"- **{c['caso']}**\n"
            for v, val, con in c["top3"]:
                s += f"  - `{v}` = {val:g} → {con:+.2f}\n"
        return s

    md = f"""# Resultados del modelo (CU-07)

Generado por `ml/entrenar_local.py`. No lo edites a mano: vuelve a correr el script.

## Cómo se evalúa
- **Datos:** focos de calor NASA FIRMS (VIIRS NOAA-20, type=0) y clima observado de Open-Meteo, un registro por municipio de Santa Cruz (56) y por día.
- **División por tiempo** (nunca se mezclan fechas): entrenamiento 2023, validación 2024-01 a 2024-06 (solo para parar el entrenamiento), **prueba 2024-07 a 2024-12** (incluye septiembre, el mes del replay). Todas las cifras de abajo son de la prueba.
- **Variable a predecir:** si hay al menos un foco en el municipio **mañana**.
- **Dos modelos XGBoost.** Si el municipio tuvo focos en los 3 días previos (d-2 a d) el riesgo es de **propagación**; si no tuvo, es de **inicio** de fuego nuevo.
- `tasa_historica_fuego` se calcula solo con 2018 a 2022, sin tocar 2023 ni 2024.
- Como pronóstico se usó el clima observado del día siguiente (en producción será el pronóstico de Open-Meteo), así que las cifras son algo optimistas.

## Modelo de propagación ({prop['filas']['prueba']:,} días-municipio de prueba)
- Fuego mañana en {prop['tasa_base_pct']['prueba']} % de los casos de prueba. **AUC {prop['auc_prueba']:.3f}** (validación {prop['auc_validacion']:.3f}).

{tabla_umb(prop)}
**Comparación con la regla simple** (en la prueba):

| Regla | Precisión | Recall | AUC de esa sola variable |
|---|---|---|---|
{regla(prop)}
| **Modelo (umbral 0.5)** | {prop['umbrales'][1]['precision']:.3f} | {prop['umbrales'][1]['recall']:.3f} | {prop['auc_prueba']:.3f} |

Variables que más pesan:
{top_imp(prop)}

Explicación SHAP (15 de septiembre de 2024):
{shap_md(prop)}
## Modelo de inicio de fuego ({ini['filas']['prueba']:,} días-municipio de prueba)
- Solo municipios **sin focos en los 3 días previos**. Fuego nuevo mañana en {ini['tasa_base_pct']['prueba']} % de los casos de prueba (en entrenamiento {ini['tasa_base_pct']['entrenamiento']} %). **AUC {ini['auc_prueba']:.3f}** (validación {ini['auc_validacion']:.3f}).
- Es un problema mucho más difícil: la probabilidad casi nunca pasa de 0.5 y con 0.75 no alerta nunca. Por eso tiene umbrales propios y nunca llega a "extremo".

{tabla_umb(ini)}
**Comparación con la regla simple** (en la prueba):

| Regla | Precisión | Recall | AUC de esa sola variable |
|---|---|---|---|
{regla(ini)}
| **Modelo (umbral 0.25)** | {ini['umbrales'][0]['precision']:.3f} | {ini['umbrales'][0]['recall']:.3f} | {ini['auc_prueba']:.3f} |

Con 0.25 el modelo acierta cerca de 1 de cada 3 alertas, unas {ini['umbrales'][0]['precision'] / (ini['tasa_base_pct']['prueba'] / 100):.1f} veces la tasa base, pero deja pasar la mayoría de los inicios.

Variables que más pesan:
{top_imp(ini)}

Explicación SHAP (septiembre de 2024):
{shap_md(ini)}
## Límites que conviene decir
- El modelo de propagación es sobre todo persistencia: los focos de hoy y de la última semana explican más de 3/4 de la ganancia.
- El de inicio solo da una señal de atención; no predice con confianza dónde empezará un fuego.
- Una sola partición de prueba (julio a diciembre de 2024, un año con muchísimo fuego): con otros años las cifras pueden ser distintas.
"""
    (Path(__file__).resolve().parent / "resultados.md").write_text(md, encoding="utf-8")


def casos_completo(te):
    """San Ignacio (flujo de la demo) y los 2 municipios con mas focos, el 15 de septiembre."""
    nombres = nombres_municipios()
    dia = te[te["fecha"] == DIA_SHAP].copy()
    dia["nombre"] = dia["municipio_id"].map(nombres).fillna("")
    san = dia[dia["nombre"].str.contains("San Ignacio")]
    otros = dia.drop(san.index).sort_values("focos_7d", ascending=False)
    return pd.concat([san.head(1), otros]).head(3).assign(caso="muchos focos")


def casos_inicio(te):
    """En septiembre de 2024: un inicio acertado, un inicio que el modelo no vio y una falsa alarma."""
    sep = te[(te["fecha"] >= "2024-09-01") & (te["fecha"] <= "2024-09-30")]
    acierto = sep[sep["y"] == 1].nlargest(1, "prob").assign(caso="inicio acertado (prob. mas alta)")
    perdido = sep[sep["y"] == 1].nsmallest(1, "prob").assign(caso="inicio que el modelo no vio (prob. mas baja)")
    alarma = sep[sep["y"] == 0].nlargest(1, "prob").assign(caso="falsa alarma (prob. mas alta sin inicio)")
    return pd.concat([acierto, perdido, alarma])


def main():
    df = pd.read_parquet(DATASET)
    prop = evaluar("MODELO 1: propagacion (hay focos manana)", df, "etiqueta",
                   lambda t: t["focos_1d"] > 0, ("hubo fuego hoy (focos_1d > 0)", "focos_1d"), casos_completo, "propagacion")
    ini = evaluar("MODELO 2: inicio de fuego (solo municipios sin focos en los 3 dias previos)", df, "inicio",
                  lambda t: t["dias_sin_lluvia"] > 10, ("dias sin lluvia > 10", "dias_sin_lluvia"), casos_inicio, "inicio")
    escribir_resultados(prop, ini)
    print(f"\nGuardado en {SALIDA} y ml/resultados.md")


if __name__ == "__main__":
    main()
