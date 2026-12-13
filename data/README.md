# data/

Datos crudos del proyecto. **Esta carpeta no se versiona** (ver `.gitignore`); solo este README. Los archivos se obtienen de las fuentes públicas que siguen.

```
data/
  firms/     CSV históricos de focos de calor (CU-06, CU-07)
  limites/   GeoJSON de límites administrativos (CU-01)
```

## data/firms/

Focos de calor históricos de NASA FIRMS, sensor **VIIRS NOAA-20**, de **2018 a 2024**, para Bolivia.

- **Nombre del archivo:** `fire_archive_J1V-C2_<id>.csv`, tal como lo entrega FIRMS.
- **Descarga:** https://firms.modaps.eosdis.nasa.gov/download/ → *Create New Request* → país Bolivia → fuente *VIIRS NOAA-20* → rango de fechas → formato CSV. Requiere una cuenta gratuita de NASA Earthdata y el enlace llega por correo.
- **Uso:** entrenamiento del modelo (CU-07), tasa histórica de fuego y focos reales del replay de septiembre de 2024 (CU-06).
- Si FIRMS divide el rango en varios archivos, se dejan todos aquí con su nombre original.

## data/limites/

Límites administrativos de Bolivia en GeoJSON (EPSG:4326), de la fuente **Humanitarian Data Exchange (HDX)**, en dos niveles:

- **Nivel 2 (provincias)** → tabla `provincia`.
- **Nivel 3 (municipios)** → tabla `municipio`.

Se filtran a Santa Cruz al cargarlos en la base con los scripts de `db/carga/`.

> Los municipios deben traer el código INE (`codigo_ine`) y geometría válida: la base rechaza geometrías inválidas (`ck_municipio_geom_valida`).
