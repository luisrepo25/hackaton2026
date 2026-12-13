-- Carga inicial (paso 3): municipios de Santa Cruz y focos de calor VIIRS NOAA-20 con type=0.
-- Idempotente: se puede correr de nuevo sin duplicar filas.
-- Espera dentro del contenedor:
--   /tmp/municipios_sc.csv   (lo genera preparar_limites.py)
--   /tmp/firms/*.csv         (CSV de FIRMS, con encabezado)
-- Las ubicaciones se asignan por interseccion; los focos fuera de Santa Cruz no se cargan.
-- Nota: codigo_ine guarda el codigo compacto de HDX (8001001), no el codigo oficial del INE.

\set ON_ERROR_STOP on
BEGIN;

-- 1. Municipios y provincias -------------------------------------------------
CREATE TEMP TABLE stg_municipio (
    prov_codigo text, prov_nombre text, mun_codigo text, mun_nombre text, geojson text
) ON COMMIT DROP;
\copy stg_municipio FROM '/tmp/municipios_sc.csv' WITH (FORMAT csv)

INSERT INTO provincia (codigo_ine, nombre)
SELECT DISTINCT prov_codigo, prov_nombre FROM stg_municipio
ON CONFLICT (codigo_ine) DO NOTHING;

INSERT INTO municipio (codigo_ine, nombre, provincia_id, geom)
SELECT s.mun_codigo, s.mun_nombre, p.id,
       ST_Multi(ST_CollectionExtract(
           ST_MakeValid(ST_SetSRID(ST_GeomFromGeoJSON(s.geojson), 4326)), 3))
FROM stg_municipio s
JOIN provincia p ON p.codigo_ine = s.prov_codigo
ON CONFLICT (codigo_ine) DO NOTHING;

-- 2. Focos de calor ----------------------------------------------------------
CREATE TEMP TABLE stg_foco (
    latitude numeric, longitude numeric, brightness numeric, scan text, track text,
    acq_date date, acq_time text, satellite text, instrument text, confidence text,
    version text, bright_t31 text, frp numeric, daynight text, type smallint
) ON COMMIT DROP;
COPY stg_foco FROM PROGRAM 'tail -q -n +2 /tmp/firms/*.csv' WITH (FORMAT csv);

-- Se pasa municipio_id ya calculado para que el trigger no repita la busqueda espacial.
INSERT INTO foco_calor (fuente, adquirido_en, geom, municipio_id, confianza, frp_mw, brillo_k, es_dia)
SELECT 'VIIRS_NOAA20_SP',
       (s.acq_date + to_timestamp(lpad(s.acq_time, 4, '0'), 'HH24MI')::time) AT TIME ZONE 'UTC',
       g.geom, m.id, s.confidence, s.frp, s.brightness, (s.daynight = 'D')
FROM stg_foco s
CROSS JOIN LATERAL (SELECT ST_SetSRID(ST_MakePoint(s.longitude, s.latitude), 4326) AS geom) g
JOIN municipio m ON ST_Intersects(m.geom, g.geom)
WHERE s.type = 0
ON CONFLICT ON CONSTRAINT uq_foco DO NOTHING;

COMMIT;
ANALYZE foco_calor;
