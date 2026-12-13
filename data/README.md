# data/

Datos crudos del proyecto. **Nada de esta carpeta se sube a GitHub** (ver `.gitignore`); solo este README. Cada persona copia los archivos a mano.

```
data/
  firms/     CSV históricos de focos de calor (CU-06, CU-07)
  limites/   GeoJSON de límites administrativos (CU-01)
```

## data/firms/

Focos de calor históricos de NASA FIRMS, sensor **VIIRS NOAA-20**, de **2018 a 2024**, para Bolivia.

- **Nombre del archivo:** `fire_archive_J1V-C2_<id>.csv` (así lo entrega FIRMS; `<id>` es el número de la solicitud y no se cambia).
- **Descarga:** https://firms.modaps.eosdis.nasa.gov/download/ → *Create New Request* → país Bolivia → fuente *VIIRS NOAA-20* → rango de fechas → formato CSV. Pide una cuenta gratuita de NASA Earthdata y te llega el enlace por correo.
- **Uso:** entrenamiento del modelo (CU-07), tasa histórica de fuego y focos reales del replay de septiembre de 2024 (CU-06).
- Si FIRMS parte el rango en varios archivos, déjalos todos aquí, con su nombre original.

## data/limites/

Límites administrativos de Bolivia en GeoJSON (EPSG:4326), en dos niveles:

- **Nivel 2 (provincias)** → tabla `provincia`.
- **Nivel 3 (municipios)** → tabla `municipio`.

Fuentes posibles (anota aquí cuál usaste y su licencia):
- geoBoundaries: https://www.geoboundaries.org (Bolivia, ADM2 y ADM3).
- GADM: https://gadm.org/download_country.html (Bolivia, niveles 2 y 3).
- INE Bolivia, si publica los límites con su código INE.

Guárdalos con un nombre que indique el nivel, por ejemplo `bol_adm2.geojson` y `bol_adm3.geojson`. Se filtra a Santa Cruz al cargarlos en la BD.

> Los municipios deben traer el código INE (`codigo_ine`) y geometría válida: la BD rechaza geometrías inválidas (`ck_municipio_geom_valida`).
