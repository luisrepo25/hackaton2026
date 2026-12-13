"""CU-07: arma el dataset de entrenamiento (un registro por municipio de Santa Cruz y por dia).

Uso (desde la raiz del repo, con el entorno de ml/):
    ml\\.venv\\Scripts\\python ml\\preparar_dataset.py

Rango del dataset (dia d): 2023-01-01 a 2024-12-30. Se usan focos y clima desde 2022-12-01
para que las ventanas de 7 y 30 dias esten completas desde el 1 de enero de 2023.

Division por tiempo (columna `particion`):
    entrenamiento  2023-01-01 .. 2023-12-31
    validacion     2024-01-01 .. 2024-06-30
    prueba         2024-07-01 .. 2024-12-30   (incluye septiembre, para el replay del CU-06)

Pasos:
  1. Lee centroides y focos (type=0) de la BD (DATABASE_URL, por defecto la local).
  2. Descarga el clima observado de Open-Meteo (archivo historico) con cache en data/clima/.
     Se puede cortar y volver a correr: solo pide los lotes que faltan. Una cache de un rango
     mayor sirve: se recorta.
  3. Guarda el clima en clima_diario (tipo='observado'), sin duplicar.
  4. Calcula variables y etiqueta, y escribe data/dataset/dataset.parquet.

Columnas (los nombres coinciden con variable_modelo.codigo):
  focos_1d, focos_3d, focos_7d   focos del municipio en el dia d, d-2..d y d-6..d
  dias_sin_lluvia                dias seguidos hasta d con menos de 1 mm (cuenta desde 2022-12-01)
  precip_30d_mm                  lluvia acumulada de d-29 a d
  mes, doy_sin, doy_cos          estacionalidad del dia d
  temp_max_c, humedad_min_pct, viento_max_kmh, viento_dir_grados, precipitacion_mm
                                 clima del dia d+1 (en entrenamiento: observado como si fuera pronostico)
  tasa_historica_fuego           % de dias con fuego del municipio, con FIRMS 2018-04-01 a 2022-12-31
  inicio                         etiqueta del experimento: solo filas con focos_3d == 0 (nulo en las demas)
  etiqueta                       1 si hay al menos un foco en el municipio el dia d+1
"""
import json
import math
import os
import sys
import time
from collections import deque
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd
import psycopg
import requests

RAIZ = Path(__file__).resolve().parent.parent
DIR_CLIMA = RAIZ / "data" / "clima"
DIR_SALIDA = RAIZ / "data" / "dataset"

DB_URL = os.environ.get("DATABASE_URL", "postgresql://postgres:postgres@localhost:5434/alerta_chaqueo")
DB_URL = DB_URL.replace("postgis://", "postgresql://")

PRIMER_DIA = date(2023, 1, 1)
ULTIMO_DIA = date(2024, 12, 30)          # d; la etiqueta usa d+1 = 2024-12-31
CLIMA_DESDE = date(2022, 12, 1)          # un mes antes, para las ventanas de 7 y 30 dias
CLIMA_HASTA = ULTIMO_DIA + timedelta(days=1)
TASA_DESDE, TASA_HASTA = date(2018, 4, 1), date(2022, 12, 31)   # tasa historica: FIRMS 2018-2022
FIN_ENTRENAMIENTO = pd.Timestamp("2023-12-31")
FIN_VALIDACION = pd.Timestamp("2024-06-30")

API = "https://archive-api.open-meteo.com/v1/archive"
VARIABLES = {
    "temperature_2m_max": "temp_max_c",
    "relative_humidity_2m_min": "humedad_min_pct",
    "wind_speed_10m_max": "viento_max_kmh",
    "wind_direction_10m_dominant": "viento_dir_grados",
    "precipitation_sum": "precipitacion_mm",
}
LOTE = 4                 # coordenadas por llamada
ESPERA_429_S = 600       # si el servicio dice "limite alcanzado", espera 10 min y reintenta

# Limite gratuito de Open-Meteo. Cada 14 dias de un lugar cuenta como 1 llamada.
# Se deja un margen por debajo del tope real.
LIMITES = [(60, 550), (3600, 4800), (86400, 9500)]   # (ventana en segundos, llamadas maximas)


class Limitador:
    """Espera lo necesario para no pasar los topes por minuto, hora y dia."""

    def __init__(self):
        self.historial = deque()          # (instante, peso)

    def esperar(self, peso):
        while True:
            ahora = time.monotonic()
            while self.historial and ahora - self.historial[0][0] > 86400:
                self.historial.popleft()
            espera = 0.0
            for ventana, tope in LIMITES:
                usado, mas_viejo = 0, None
                for t, p in self.historial:
                    if ahora - t <= ventana:
                        usado += p
                        mas_viejo = t if mas_viejo is None else mas_viejo
                if usado + peso > tope and mas_viejo is not None:
                    espera = max(espera, ventana - (ahora - mas_viejo) + 1)
            if espera <= 0:
                return
            print(f"  limite gratuito: espero {espera:.0f}s", flush=True)
            time.sleep(espera)

    def registrar(self, peso):
        self.historial.append((time.monotonic(), peso))


limitador = Limitador()


def peso_llamada(n_lugares):
    dias = (CLIMA_HASTA - CLIMA_DESDE).days + 1
    return n_lugares * math.ceil(dias / 14)


def leer_tasa_historica():
    """% de dias con fuego por municipio con FIRMS 2018-04-01 .. 2022-12-31 (foco_calor viene de data/firms/).
    No usa 2023 ni 2024, asi que no filtra datos del periodo de entrenamiento ni de evaluacion."""
    dias = (TASA_HASTA - TASA_DESDE).days + 1
    with psycopg.connect(DB_URL) as con, con.cursor() as cur:
        cur.execute("SELECT municipio_id, count(DISTINCT fecha_local) FROM foco_calor "
                    "WHERE municipio_id IS NOT NULL AND fecha_local BETWEEN %s AND %s GROUP BY 1",
                    (TASA_DESDE, TASA_HASTA))
        con_fuego = dict(cur.fetchall())
    return {m: round(100.0 * n / dias, 2) for m, n in con_fuego.items()}


def leer_bd():
    with psycopg.connect(DB_URL) as con, con.cursor() as cur:
        cur.execute("SELECT m.id, ST_Y(m.centroide), ST_X(m.centroide) FROM municipio m "
                    "WHERE m.activo ORDER BY m.id")
        mun = pd.DataFrame(cur.fetchall(), columns=["municipio_id", "lat", "lon"])
        cur.execute("SELECT municipio_id, fecha_local, count(*) FROM foco_calor "
                    "WHERE municipio_id IS NOT NULL AND fecha_local BETWEEN %s AND %s GROUP BY 1, 2",
                    (CLIMA_DESDE, CLIMA_HASTA))
        focos = pd.DataFrame(cur.fetchall(), columns=["municipio_id", "fecha", "focos"])
    focos["fecha"] = pd.to_datetime(focos["fecha"])
    focos["focos"] = focos["focos"].astype(int)
    return mun, focos


def pedir(lat, lon):
    """Una llamada con varias coordenadas; reintenta si el servicio pide esperar."""
    params = {
        "latitude": ",".join(f"{v:.4f}" for v in lat),
        "longitude": ",".join(f"{v:.4f}" for v in lon),
        "start_date": CLIMA_DESDE.isoformat(), "end_date": CLIMA_HASTA.isoformat(),
        "daily": ",".join(VARIABLES), "timezone": "America/La_Paz",
    }
    peso = peso_llamada(len(lat))
    for intento in range(1, 13):
        limitador.esperar(peso)
        limitador.registrar(peso)
        r = requests.get(API, params=params, timeout=120)
        if r.status_code == 200:
            datos = r.json()
            return datos if isinstance(datos, list) else [datos]
        if r.status_code == 429 or r.status_code >= 500:
            print(f"  servicio ocupado ({r.status_code}); espero {ESPERA_429_S}s (intento {intento})", flush=True)
            time.sleep(ESPERA_429_S)
            continue
        raise RuntimeError(f"Open-Meteo {r.status_code}: {r.text[:300]}")
    raise RuntimeError("Open-Meteo: demasiados reintentos")


def recortar(bloque):
    """Deja solo CLIMA_DESDE..CLIMA_HASTA en un bloque de respuesta. None si no cubre el rango."""
    tiempos = bloque["daily"]["time"]
    desde, hasta = CLIMA_DESDE.isoformat(), CLIMA_HASTA.isoformat()
    if not tiempos or tiempos[0] > desde or tiempos[-1] < hasta:
        return None
    idx = [i for i, t in enumerate(tiempos) if desde <= t <= hasta]
    return {**bloque, "daily": {k: [v[i] for i in idx] for k, v in bloque["daily"].items()}}


def leer_cache(ids):
    """Busca en data/clima/ un archivo de estos municipios que cubra el rango y lo recorta.
    Devuelve None si no hay ninguno valido (inexistente o danado): entonces se vuelve a pedir."""
    for archivo in sorted(DIR_CLIMA.glob(f"lote_{ids[0]:03d}_{ids[-1]:03d}_*.json")):
        try:
            datos = json.loads(archivo.read_text(encoding="utf-8"))
            if not (isinstance(datos, list) and len(datos) == len(ids)):
                raise ValueError("numero de municipios distinto")
            bloques = [recortar(b) for b in datos]
            if all(b is not None for b in bloques):
                return bloques
        except (json.JSONDecodeError, OSError, KeyError, ValueError):
            print(f"  cache danada, se ignora: {archivo.name}", flush=True)
    return None


def descargar_clima(mun):
    DIR_CLIMA.mkdir(parents=True, exist_ok=True)
    tablas = []
    lotes = [mun.iloc[i:i + LOTE] for i in range(0, len(mun), LOTE)]
    for n, lote in enumerate(lotes, 1):
        ids = lote["municipio_id"].tolist()
        respuesta = leer_cache(ids)
        if respuesta is None:
            print(f"Lote {n}/{len(lotes)}: municipios {ids}", flush=True)
            datos = pedir(lote["lat"].tolist(), lote["lon"].tolist())
            archivo = DIR_CLIMA / f"lote_{ids[0]:03d}_{ids[-1]:03d}_{CLIMA_DESDE}_{CLIMA_HASTA}.json"
            # Escritura atomica: si el proceso se corta, nunca queda un archivo a medias
            temporal = archivo.with_suffix(".tmp")
            temporal.write_text(json.dumps(datos), encoding="utf-8")
            temporal.replace(archivo)
            respuesta = [recortar(b) for b in datos]
            time.sleep(2)
        else:
            print(f"Lote {n}/{len(lotes)}: ya estaba en cache", flush=True)
        for mid, bloque in zip(ids, respuesta):
            d = pd.DataFrame(bloque["daily"]).rename(columns={"time": "fecha", **VARIABLES})
            d.insert(0, "municipio_id", mid)
            tablas.append(d)
    clima = pd.concat(tablas, ignore_index=True)
    clima["fecha"] = pd.to_datetime(clima["fecha"])
    return clima


def guardar_clima(clima):
    """Inserta en clima_diario como 'observado' (emitido_en = fecha). No duplica."""
    def num(v, tipo=float):
        return None if pd.isna(v) else tipo(v)

    filas = [
        (int(r.municipio_id), r.fecha.date(), r.fecha.date(), num(r.temp_max_c), num(r.humedad_min_pct),
         num(r.viento_max_kmh), num(r.viento_dir_grados, int), num(r.precipitacion_mm))
        for r in clima.itertuples(index=False)
    ]
    with psycopg.connect(DB_URL) as con, con.cursor() as cur:
        cur.executemany(
            "INSERT INTO clima_diario (municipio_id, fecha, tipo, emitido_en, temp_max_c, humedad_min_pct, "
            "viento_max_kmh, viento_dir_grados, precipitacion_mm) "
            "VALUES (%s, %s, 'observado', %s, %s, %s, %s, %s, %s) ON CONFLICT ON CONSTRAINT uq_clima DO NOTHING",
            filas)
    print(f"clima_diario: {len(filas)} filas procesadas (las repetidas se ignoran)", flush=True)


def construir(mun, focos, clima):
    dias = pd.date_range(CLIMA_DESDE, CLIMA_HASTA, freq="D")
    malla = pd.MultiIndex.from_product([mun["municipio_id"], dias], names=["municipio_id", "fecha"]).to_frame(index=False)
    df = malla.merge(clima, on=["municipio_id", "fecha"], how="left")
    df = df.merge(focos, on=["municipio_id", "fecha"], how="left")
    df["focos"] = df["focos"].fillna(0)
    if df["precipitacion_mm"].isna().any():
        raise RuntimeError("Hay dias sin dato de lluvia en el clima descargado")
    df = df.sort_values(["municipio_id", "fecha"]).reset_index(drop=True)
    g = df.groupby("municipio_id", sort=False)

    df["focos_1d"] = df["focos"]
    df["focos_3d"] = g["focos"].transform(lambda s: s.rolling(3, min_periods=1).sum())
    df["focos_7d"] = g["focos"].transform(lambda s: s.rolling(7, min_periods=1).sum())
    df["precip_30d_mm"] = g["precipitacion_mm"].transform(lambda s: s.rolling(30, min_periods=1).sum())

    seco = (df["precipitacion_mm"] < 1).astype(int)
    grupo = (seco == 0).groupby(df["municipio_id"]).cumsum()          # cambia con cada dia lluvioso
    df["dias_sin_lluvia"] = seco.groupby([df["municipio_id"], grupo]).cumsum()

    df["mes"] = df["fecha"].dt.month
    ang = 2 * np.pi * (df["fecha"].dt.day_of_year - 1) / 365.25
    df["doy_sin"], df["doy_cos"] = np.sin(ang), np.cos(ang)

    # Clima del dia d+1 (el observado hace de pronostico) y etiqueta
    for col in VARIABLES.values():
        df[col] = g[col].shift(-1)
    df["etiqueta"] = (g["focos"].shift(-1) > 0).astype("int8")

    # Tasa historica: % de dias con fuego del municipio, con FIRMS 2018-2022 (ver leer_tasa_historica)
    df["tasa_historica_fuego"] = df["municipio_id"].map(leer_tasa_historica()).fillna(0.0)

    # Experimento "inicio de fuego": solo filas sin focos en d-2..d; vale 1 si aparece fuego en d+1
    df["inicio"] = df["etiqueta"].where(df["focos_3d"] == 0).astype("Int8")

    df = df[(df["fecha"] >= pd.Timestamp(PRIMER_DIA)) & (df["fecha"] <= pd.Timestamp(ULTIMO_DIA))].copy()
    df["particion"] = np.where(df["fecha"] <= FIN_ENTRENAMIENTO, "entrenamiento",
                               np.where(df["fecha"] <= FIN_VALIDACION, "validacion", "prueba"))
    columnas = ["municipio_id", "fecha", "particion", "focos_1d", "focos_3d", "focos_7d", "dias_sin_lluvia",
                "precip_30d_mm", "mes", "doy_sin", "doy_cos", "temp_max_c", "humedad_min_pct",
                "viento_max_kmh", "viento_dir_grados", "precipitacion_mm", "tasa_historica_fuego", "etiqueta", "inicio"]
    return df[columnas].reset_index(drop=True)


def main():
    mun, focos = leer_bd()
    print(f"{len(mun)} municipios, {len(focos)} combinaciones municipio-dia con focos", flush=True)
    if mun.empty:
        sys.exit("No hay municipios en la BD: carga primero db/carga/cargar_datos.sql")
    clima = descargar_clima(mun)
    guardar_clima(clima)
    df = construir(mun, focos, clima)

    DIR_SALIDA.mkdir(parents=True, exist_ok=True)
    salida = DIR_SALIDA / "dataset.parquet"
    df.to_parquet(salida, index=False)

    pd.set_option("display.width", 220, "display.max_columns", 30)
    print(f"\nGuardado: {salida}")
    print(f"Total de filas: {len(df):,}  |  columnas con nulos: "
          f"{df.isna().sum()[lambda s: s > 0].to_dict()}")
    print("\nFilas por particion:")
    print(df.groupby("particion")["etiqueta"].agg(filas="size", pct_1=lambda s: round(s.mean() * 100, 2)).to_string())
    por_mes = df.groupby(df["fecha"].dt.strftime("%Y-%m"))["etiqueta"].agg(filas="size", pct_etiqueta_1=lambda s: round(s.mean() * 100, 2))
    print("\n% de etiquetas 1 por mes:")
    print(por_mes.to_string())
    print("\n5 filas de ejemplo:")
    print(df.sample(5, random_state=7).to_string(index=False))


if __name__ == "__main__":
    main()
