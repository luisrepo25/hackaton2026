"""Prepara los limites de Santa Cruz (HDX, nivel 3) como CSV para cargar en la BD.

Uso: py -I preparar_limites.py <bol_adm3.geojson> <salida.csv>
Solo usa la biblioteca estandar. No toca la BD.
"""
import csv
import json
import sys

entrada, salida = sys.argv[1], sys.argv[2]


def compactar(pcode: str) -> str:
    """BOL.008.001.001 -> 8001001 ; BOL.008.001 -> 8001 (codigo HDX, no INE)."""
    partes = pcode.split(".")[1:]
    return str(int(partes[0])) + "".join(f"{int(p):03d}" for p in partes[1:])


with open(entrada, encoding="utf-8") as f:
    datos = json.load(f)

n = 0
with open(salida, "w", newline="", encoding="utf-8") as out:
    w = csv.writer(out)
    for ft in datos["features"]:
        p = ft["properties"]
        if p["adm1_name"] != "Santa Cruz":
            continue
        w.writerow([
            compactar(p["adm2_pcode"]), p["adm2_name"].strip(),
            compactar(p["adm3_pcode"]), p["adm3_name"].strip(),
            json.dumps(ft["geometry"], separators=(",", ":")),
        ])
        n += 1
print(f"{n} municipios de Santa Cruz escritos en {salida}")
