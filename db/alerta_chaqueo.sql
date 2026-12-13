-- =====================================================================
-- Alerta Chaqueo - Base de datos
-- Motor: PostgreSQL 15+ con PostGIS 3 (Amazon RDS for PostgreSQL)
-- Modelo operativo (esquema public): normalizado en 3FN
-- Modelo analitico (esquema analitica): estrella, grano municipio x dia
-- Ejecutar completo una sola vez sobre una base vacia:
--   psql -h <host> -U <usuario> -d alerta_chaqueo -f alerta_chaqueo.sql
-- Los usuarios con login (operadores, administradores) los maneja
-- django.contrib.auth; aqui solo se guarda su id cuando hace falta.
-- =====================================================================

BEGIN;

CREATE EXTENSION IF NOT EXISTS postgis;
CREATE EXTENSION IF NOT EXISTS citext;

-- ---------------------------------------------------------------------
-- 1. Tipos enumerados
-- ---------------------------------------------------------------------
CREATE TYPE tipo_clima        AS ENUM ('observado', 'pronostico');
CREATE TYPE tipo_ejecucion    AS ENUM ('diaria', 'replay', 'manual');
CREATE TYPE estado_ejecucion  AS ENUM ('en_curso', 'exitosa', 'parcial', 'fallida');
CREATE TYPE origen_texto      AS ENUM ('bedrock', 'plantilla');
CREATE TYPE canal_alerta      AS ENUM ('sms', 'email');
CREATE TYPE estado_alerta     AS ENUM ('pendiente', 'enviada', 'fallida');

-- ---------------------------------------------------------------------
-- 2. Catalogos
-- ---------------------------------------------------------------------
CREATE TABLE provincia (
    id          smallint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    codigo_ine  varchar(6)   NOT NULL UNIQUE,
    nombre      varchar(80)  NOT NULL UNIQUE
);

CREATE TABLE municipio (
    id            smallint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    codigo_ine    varchar(8)   NOT NULL UNIQUE,
    nombre        varchar(80)  NOT NULL,
    provincia_id  smallint     NOT NULL REFERENCES provincia(id) ON DELETE RESTRICT,
    geom          geometry(MultiPolygon, 4326) NOT NULL,
    centroide     geometry(Point, 4326) GENERATED ALWAYS AS (ST_PointOnSurface(geom)) STORED,
    area_km2      numeric(10,2) GENERATED ALWAYS AS (round((ST_Area(geom::geography) / 1e6)::numeric, 2)) STORED,
    activo        boolean      NOT NULL DEFAULT true,
    CONSTRAINT uq_municipio_nombre_provincia UNIQUE (provincia_id, nombre),
    CONSTRAINT ck_municipio_geom_valida CHECK (ST_IsValid(geom))
);
CREATE INDEX ix_municipio_geom ON municipio USING gist (geom);
CREATE INDEX ix_municipio_provincia ON municipio (provincia_id);

-- Niveles de riesgo con sus umbrales de probabilidad [min, max)
CREATE TABLE nivel_riesgo (
    id        smallint PRIMARY KEY,
    codigo    varchar(12)  NOT NULL UNIQUE,
    nombre    varchar(30)  NOT NULL,
    prob_min  numeric(5,4) NOT NULL CHECK (prob_min >= 0 AND prob_min < 1),
    prob_max  numeric(5,4) NOT NULL CHECK (prob_max > 0 AND prob_max <= 1.0001),
    color_hex char(7)      NOT NULL CHECK (color_hex ~ '^#[0-9A-Fa-f]{6}$'),
    dispara_alerta boolean NOT NULL DEFAULT false,
    CONSTRAINT ck_nivel_rango CHECK (prob_min < prob_max)
);

-- Perfil de quien recibe la recomendacion
CREATE TABLE perfil (
    codigo  varchar(12) PRIMARY KEY,
    nombre  varchar(40) NOT NULL
);

-- Variables que usa el modelo y como explicarlas en palabras
CREATE TABLE variable_modelo (
    codigo          varchar(40)  PRIMARY KEY,
    nombre_legible  varchar(80)  NOT NULL,
    unidad          varchar(20),
    plantilla_texto varchar(160) NOT NULL   -- ej: 'viento de {valor} km/h'
);

-- ---------------------------------------------------------------------
-- 3. Datos de entrada (CU-03, CU-06, CU-07)
-- ---------------------------------------------------------------------
CREATE TABLE foco_calor (
    id               bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    fuente           varchar(24)  NOT NULL,   -- VIIRS_SNPP_NRT, VIIRS_NOAA20_SP, ...
    adquirido_en     timestamptz  NOT NULL,
    fecha_local      date         NOT NULL,   -- fecha en hora de Bolivia
    geom             geometry(Point, 4326) NOT NULL,
    municipio_id     smallint     REFERENCES municipio(id) ON DELETE SET NULL,
    confianza        varchar(10),
    frp_mw           numeric(8,2) CHECK (frp_mw IS NULL OR frp_mw >= 0),
    brillo_k         numeric(6,2),
    es_dia           boolean,
    creado_en        timestamptz  NOT NULL DEFAULT now(),
    CONSTRAINT uq_foco UNIQUE (fuente, adquirido_en, geom)
);
CREATE INDEX ix_foco_geom ON foco_calor USING gist (geom);
CREATE INDEX ix_foco_municipio_fecha ON foco_calor (municipio_id, fecha_local);
CREATE INDEX ix_foco_fecha ON foco_calor (fecha_local);

-- Clima diario por municipio (centroide). Observado o pronosticado.
CREATE TABLE clima_diario (
    id                 bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    municipio_id       smallint     NOT NULL REFERENCES municipio(id) ON DELETE CASCADE,
    fecha              date         NOT NULL,
    tipo               tipo_clima   NOT NULL,
    emitido_en         date         NOT NULL,  -- dia en que se consulto (= fecha si observado)
    temp_max_c         numeric(4,1),
    humedad_min_pct    numeric(4,1) CHECK (humedad_min_pct IS NULL OR humedad_min_pct BETWEEN 0 AND 100),
    viento_max_kmh     numeric(5,1) CHECK (viento_max_kmh IS NULL OR viento_max_kmh >= 0),
    viento_dir_grados  smallint     CHECK (viento_dir_grados IS NULL OR viento_dir_grados BETWEEN 0 AND 360),
    precipitacion_mm   numeric(6,1) CHECK (precipitacion_mm IS NULL OR precipitacion_mm >= 0),
    pm25_max_ugm3      numeric(6,1) CHECK (pm25_max_ugm3 IS NULL OR pm25_max_ugm3 >= 0),
    CONSTRAINT uq_clima UNIQUE (municipio_id, fecha, tipo, emitido_en)
);
CREATE INDEX ix_clima_fecha ON clima_diario (fecha);

-- ---------------------------------------------------------------------
-- 4. Modelo y ejecuciones del pipeline (CU-03, CU-07)
-- ---------------------------------------------------------------------
CREATE TABLE modelo_version (
    id                  smallint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    nombre              varchar(60)  NOT NULL UNIQUE,
    endpoint_sagemaker  varchar(120) NOT NULL,
    artefacto_s3        varchar(300) NOT NULL,
    entrenado_desde     date         NOT NULL,
    entrenado_hasta     date         NOT NULL,
    auc                 numeric(5,4) CHECK (auc IS NULL OR auc BETWEEN 0 AND 1),
    recall_alto         numeric(5,4) CHECK (recall_alto IS NULL OR recall_alto BETWEEN 0 AND 1),
    metricas            jsonb        NOT NULL DEFAULT '{}'::jsonb,
    activo              boolean      NOT NULL DEFAULT false,
    creado_en           timestamptz  NOT NULL DEFAULT now(),
    CONSTRAINT ck_modelo_periodo CHECK (entrenado_desde <= entrenado_hasta)
);
-- Solo un modelo activo a la vez
CREATE UNIQUE INDEX uq_modelo_un_activo ON modelo_version (activo) WHERE activo;

CREATE TABLE ejecucion_pipeline (
    id                 bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    fecha_objetivo     date             NOT NULL,
    tipo               tipo_ejecucion   NOT NULL DEFAULT 'diaria',
    estado             estado_ejecucion NOT NULL DEFAULT 'en_curso',
    modelo_version_id  smallint         NOT NULL REFERENCES modelo_version(id) ON DELETE RESTRICT,
    step_functions_arn varchar(300),
    iniciado_en        timestamptz      NOT NULL DEFAULT now(),
    terminado_en       timestamptz,
    detalle_error      text,
    CONSTRAINT ck_ejecucion_tiempos CHECK (terminado_en IS NULL OR terminado_en >= iniciado_en)
);
CREATE INDEX ix_ejecucion_fecha ON ejecucion_pipeline (fecha_objetivo, iniciado_en DESC);

-- ---------------------------------------------------------------------
-- 5. Prediccion, factores y recomendaciones (CU-01..06, CU-10)
-- ---------------------------------------------------------------------
CREATE TABLE prediccion_riesgo (
    id                 bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    municipio_id       smallint     NOT NULL REFERENCES municipio(id) ON DELETE CASCADE,
    fecha_objetivo     date         NOT NULL,
    ejecucion_id       bigint       NOT NULL REFERENCES ejecucion_pipeline(id) ON DELETE RESTRICT,
    probabilidad       numeric(5,4) NOT NULL CHECK (probabilidad BETWEEN 0 AND 1),
    nivel_riesgo_id    smallint     NOT NULL REFERENCES nivel_riesgo(id),
    datos_parciales    boolean      NOT NULL DEFAULT false,
    creado_en          timestamptz  NOT NULL DEFAULT now(),
    actualizado_en     timestamptz  NOT NULL DEFAULT now(),
    CONSTRAINT uq_prediccion UNIQUE (municipio_id, fecha_objetivo)
);
CREATE INDEX ix_prediccion_fecha_nivel ON prediccion_riesgo (fecha_objetivo, nivel_riesgo_id);
CREATE INDEX ix_prediccion_ejecucion ON prediccion_riesgo (ejecucion_id);

-- Los 3 factores que mas pesan en cada prediccion (contribuciones SHAP)
CREATE TABLE prediccion_factor (
    prediccion_id    bigint       NOT NULL REFERENCES prediccion_riesgo(id) ON DELETE CASCADE,
    orden            smallint     NOT NULL CHECK (orden BETWEEN 1 AND 5),
    variable_codigo  varchar(40)  NOT NULL REFERENCES variable_modelo(codigo),
    valor            numeric(12,4) NOT NULL,
    contribucion     numeric(8,5)  NOT NULL,
    PRIMARY KEY (prediccion_id, orden),
    CONSTRAINT uq_factor_variable UNIQUE (prediccion_id, variable_codigo)
);

CREATE TABLE recomendacion (
    id               bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    prediccion_id    bigint       NOT NULL REFERENCES prediccion_riesgo(id) ON DELETE CASCADE,
    perfil_codigo    varchar(12)  NOT NULL REFERENCES perfil(codigo),
    titular          varchar(120) NOT NULL,
    origen           origen_texto NOT NULL,
    modelo_llm       varchar(80),
    bloqueado_guardrail boolean   NOT NULL DEFAULT false,
    audio_s3_key     varchar(300),   -- CU-12 (Polly)
    generado_en      timestamptz  NOT NULL DEFAULT now(),
    CONSTRAINT uq_recomendacion UNIQUE (prediccion_id, perfil_codigo),
    CONSTRAINT ck_recomendacion_llm CHECK (origen = 'plantilla' OR modelo_llm IS NOT NULL)
);

CREATE TABLE recomendacion_accion (
    recomendacion_id bigint       NOT NULL REFERENCES recomendacion(id) ON DELETE CASCADE,
    orden            smallint     NOT NULL CHECK (orden BETWEEN 1 AND 5),
    texto            varchar(200) NOT NULL,
    PRIMARY KEY (recomendacion_id, orden)
);

-- Resumen diario para operadores de emergencia (CU-10)
CREATE TABLE resumen_operativo (
    id              bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    fecha_objetivo  date         NOT NULL UNIQUE,
    ejecucion_id    bigint       NOT NULL REFERENCES ejecucion_pipeline(id) ON DELETE RESTRICT,
    texto           text         NOT NULL,
    origen          origen_texto NOT NULL,
    generado_en     timestamptz  NOT NULL DEFAULT now()
);

-- ---------------------------------------------------------------------
-- 6. Suscriptores y alertas (CU-08, CU-09, CU-13)
-- ---------------------------------------------------------------------
CREATE TABLE suscriptor (
    id               bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    nombre           varchar(100) NOT NULL,
    celular_e164     varchar(16)  NOT NULL UNIQUE CHECK (celular_e164 ~ '^\+[1-9][0-9]{7,14}$'),
    email            citext       UNIQUE CHECK (email IS NULL OR email ~ '^[^@\s]+@[^@\s]+\.[^@\s]+$'),
    perfil_codigo    varchar(12)  NOT NULL REFERENCES perfil(codigo),
    verificado       boolean      NOT NULL DEFAULT false,
    verificado_en    timestamptz,
    activo           boolean      NOT NULL DEFAULT true,
    registrado_por_usuario_id integer,   -- id de auth_user de Django (operador), opcional
    creado_en        timestamptz  NOT NULL DEFAULT now(),
    CONSTRAINT ck_suscriptor_verificado CHECK (verificado = (verificado_en IS NOT NULL))
);

-- Un suscriptor puede seguir varios municipios
CREATE TABLE suscripcion (
    suscriptor_id    bigint   NOT NULL REFERENCES suscriptor(id) ON DELETE CASCADE,
    municipio_id     smallint NOT NULL REFERENCES municipio(id) ON DELETE CASCADE,
    nivel_minimo_id  smallint NOT NULL REFERENCES nivel_riesgo(id),
    activa           boolean  NOT NULL DEFAULT true,
    creado_en        timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (suscriptor_id, municipio_id)
);
CREATE INDEX ix_suscripcion_municipio ON suscripcion (municipio_id) WHERE activa;

CREATE TABLE alerta_enviada (
    id               bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    suscriptor_id    bigint        NOT NULL,
    municipio_id     smallint      NOT NULL,
    prediccion_id    bigint        NOT NULL REFERENCES prediccion_riesgo(id) ON DELETE CASCADE,
    canal            canal_alerta  NOT NULL,
    mensaje          varchar(320)  NOT NULL,
    estado           estado_alerta NOT NULL DEFAULT 'pendiente',
    intentos         smallint      NOT NULL DEFAULT 0 CHECK (intentos BETWEEN 0 AND 10),
    sns_message_id   varchar(100),
    error            text,
    creado_en        timestamptz   NOT NULL DEFAULT now(),
    enviado_en       timestamptz,
    FOREIGN KEY (suscriptor_id, municipio_id) REFERENCES suscripcion(suscriptor_id, municipio_id) ON DELETE CASCADE,
    CONSTRAINT uq_alerta UNIQUE (suscriptor_id, prediccion_id, canal),
    CONSTRAINT ck_alerta_sms_largo CHECK (canal <> 'sms' OR char_length(mensaje) <= 160),
    CONSTRAINT ck_alerta_enviada CHECK (estado <> 'enviada' OR enviado_en IS NOT NULL)
);
CREATE INDEX ix_alerta_pendiente ON alerta_enviada (estado) WHERE estado <> 'enviada';

-- ---------------------------------------------------------------------
-- 7. Copiloto (CU-05)
-- ---------------------------------------------------------------------
CREATE TABLE consulta_copiloto (
    id               bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    cliente_hash     char(64)     NOT NULL,   -- sha256 de IP + user agent (no se guarda la IP)
    usuario_id       integer,                  -- auth_user de Django, si inicio sesion
    municipio_id     smallint     NOT NULL REFERENCES municipio(id) ON DELETE CASCADE,
    perfil_codigo    varchar(12)  NOT NULL REFERENCES perfil(codigo),
    fecha_contexto   date         NOT NULL,
    pregunta         varchar(1000) NOT NULL,
    respuesta        text,
    bloqueado_guardrail boolean   NOT NULL DEFAULT false,
    modelo_llm       varchar(80),
    tokens_entrada   integer      CHECK (tokens_entrada IS NULL OR tokens_entrada >= 0),
    tokens_salida    integer      CHECK (tokens_salida IS NULL OR tokens_salida >= 0),
    latencia_ms      integer      CHECK (latencia_ms IS NULL OR latencia_ms >= 0),
    creado_en        timestamptz  NOT NULL DEFAULT now()
);
CREATE INDEX ix_consulta_cliente_tiempo ON consulta_copiloto (cliente_hash, creado_en DESC);

-- ---------------------------------------------------------------------
-- 8. Funciones y triggers
-- ---------------------------------------------------------------------
-- Nivel que corresponde a una probabilidad
CREATE FUNCTION fn_nivel_de(p numeric) RETURNS smallint
LANGUAGE sql STABLE AS $$
    SELECT id FROM nivel_riesgo WHERE p >= prob_min AND p < prob_max ORDER BY id LIMIT 1
$$;

-- Asigna el nivel automaticamente y mantiene actualizado_en
CREATE FUNCTION tg_prediccion_nivel() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    NEW.nivel_riesgo_id := fn_nivel_de(NEW.probabilidad);
    IF NEW.nivel_riesgo_id IS NULL THEN
        RAISE EXCEPTION 'No hay nivel_riesgo para la probabilidad %', NEW.probabilidad;
    END IF;
    NEW.actualizado_en := now();
    RETURN NEW;
END $$;
CREATE TRIGGER trg_prediccion_nivel
    BEFORE INSERT OR UPDATE OF probabilidad ON prediccion_riesgo
    FOR EACH ROW EXECUTE FUNCTION tg_prediccion_nivel();

-- Asigna el municipio al foco por ubicacion y calcula la fecha local de Bolivia
CREATE FUNCTION tg_foco_municipio() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    IF NEW.municipio_id IS NULL THEN
        SELECT m.id INTO NEW.municipio_id
        FROM municipio m
        WHERE ST_Intersects(m.geom, NEW.geom)
        ORDER BY m.id LIMIT 1;
    END IF;
    NEW.fecha_local := (NEW.adquirido_en AT TIME ZONE 'America/La_Paz')::date;
    RETURN NEW;
END $$;
CREATE TRIGGER trg_foco_municipio
    BEFORE INSERT OR UPDATE OF geom, adquirido_en ON foco_calor
    FOR EACH ROW EXECUTE FUNCTION tg_foco_municipio();

-- Una ejecucion terminada debe tener fecha de fin
CREATE FUNCTION tg_ejecucion_fin() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    IF NEW.estado <> 'en_curso' AND NEW.terminado_en IS NULL THEN
        NEW.terminado_en := now();
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER trg_ejecucion_fin
    BEFORE INSERT OR UPDATE OF estado ON ejecucion_pipeline
    FOR EACH ROW EXECUTE FUNCTION tg_ejecucion_fin();

-- CU-05: cuantas preguntas hizo un cliente en la ultima hora
CREATE FUNCTION fn_consultas_ultima_hora(p_cliente char(64)) RETURNS integer
LANGUAGE sql STABLE AS $$
    SELECT count(*)::integer FROM consulta_copiloto
    WHERE cliente_hash = p_cliente AND creado_en > now() - interval '1 hour'
$$;

-- CU-01 / CU-06: ultima fecha con prediccion disponible hasta una fecha dada
CREATE FUNCTION fn_fecha_disponible(p_fecha date) RETURNS date
LANGUAGE sql STABLE AS $$
    SELECT max(fecha_objetivo) FROM prediccion_riesgo WHERE fecha_objetivo <= p_fecha
$$;

-- ---------------------------------------------------------------------
-- 9. Vistas para la API
-- ---------------------------------------------------------------------
-- CU-01 / CU-02 / CU-06: mapa y detalle por municipio y fecha
CREATE VIEW v_mapa_riesgo AS
SELECT p.fecha_objetivo,
       m.id            AS municipio_id,
       m.codigo_ine,
       m.nombre        AS municipio,
       pr.nombre       AS provincia,
       p.probabilidad,
       n.codigo        AS nivel,
       n.nombre        AS nivel_nombre,
       n.color_hex,
       p.datos_parciales,
       e.estado        AS estado_ejecucion,
       p.actualizado_en,
       m.geom
FROM prediccion_riesgo p
JOIN municipio m           ON m.id = p.municipio_id
JOIN provincia pr          ON pr.id = m.provincia_id
JOIN nivel_riesgo n        ON n.id = p.nivel_riesgo_id
JOIN ejecucion_pipeline e  ON e.id = p.ejecucion_id
WHERE m.activo;

-- CU-02: factores en palabras
CREATE VIEW v_factores_texto AS
SELECT f.prediccion_id, f.orden, f.variable_codigo, f.valor, f.contribucion,
       replace(v.plantilla_texto, '{valor}', trim(to_char(f.valor, 'FM999999990.##'))) AS texto
FROM prediccion_factor f
JOIN variable_modelo v ON v.codigo = f.variable_codigo;

-- CU-09: a quien hay que avisar hoy
CREATE VIEW v_alertas_por_enviar AS
SELECT s.id AS suscriptor_id, s.celular_e164, s.email, s.perfil_codigo,
       su.municipio_id, m.nombre AS municipio,
       p.id AS prediccion_id, p.fecha_objetivo, n.codigo AS nivel, n.nombre AS nivel_nombre
FROM suscripcion su
JOIN suscriptor s          ON s.id = su.suscriptor_id
JOIN municipio m           ON m.id = su.municipio_id
JOIN prediccion_riesgo p   ON p.municipio_id = su.municipio_id
JOIN nivel_riesgo n        ON n.id = p.nivel_riesgo_id
JOIN nivel_riesgo nmin     ON nmin.id = su.nivel_minimo_id
WHERE su.activa AND s.activo AND s.verificado
  AND n.dispara_alerta
  AND n.id >= nmin.id
  AND NOT EXISTS (SELECT 1 FROM alerta_enviada a
                  WHERE a.suscriptor_id = s.id AND a.prediccion_id = p.id AND a.estado = 'enviada');

-- CU-10: ranking del dia con cambio respecto al dia anterior
CREATE VIEW v_ranking_operativo AS
SELECT p.fecha_objetivo, m.id AS municipio_id, m.nombre AS municipio,
       p.probabilidad, n.codigo AS nivel,
       p.probabilidad - ant.probabilidad AS cambio_vs_ayer,
       (SELECT count(*) FROM foco_calor fc
         WHERE fc.municipio_id = m.id
           AND fc.fecha_local BETWEEN p.fecha_objetivo - 3 AND p.fecha_objetivo - 1) AS focos_ultimos_3_dias,
       rank() OVER (PARTITION BY p.fecha_objetivo ORDER BY p.probabilidad DESC) AS puesto
FROM prediccion_riesgo p
JOIN municipio m    ON m.id = p.municipio_id
JOIN nivel_riesgo n ON n.id = p.nivel_riesgo_id
LEFT JOIN prediccion_riesgo ant
       ON ant.municipio_id = p.municipio_id AND ant.fecha_objetivo = p.fecha_objetivo - 1;

-- ---------------------------------------------------------------------
-- 10. Capa analitica en estrella (evaluacion del modelo, replay, video)
--     Hecho: fact_riesgo_diario (grano municipio x dia)
--     Dimensiones: dim_fecha, dim_municipio (provincia aplanada, sin copo
--     de nieve), dim_nivel, dim_modelo
-- ---------------------------------------------------------------------
CREATE SCHEMA analitica;

CREATE TABLE analitica.dim_fecha (
    fecha_id      integer PRIMARY KEY,          -- AAAAMMDD
    fecha         date    NOT NULL UNIQUE,
    anio          smallint NOT NULL,
    mes           smallint NOT NULL,
    nombre_mes    varchar(12) NOT NULL,
    dia           smallint NOT NULL,
    dia_semana    smallint NOT NULL,            -- 1 = lunes
    temporada_chaqueo boolean NOT NULL          -- julio a octubre
);
INSERT INTO analitica.dim_fecha
SELECT to_char(d, 'YYYYMMDD')::integer,
       d::date,
       extract(year FROM d)::smallint,
       extract(month FROM d)::smallint,
       (ARRAY['enero','febrero','marzo','abril','mayo','junio','julio','agosto',
              'septiembre','octubre','noviembre','diciembre'])[extract(month FROM d)::int],
       extract(day FROM d)::smallint,
       extract(isodow FROM d)::smallint,
       extract(month FROM d) BETWEEN 7 AND 10
FROM generate_series(date '2012-01-01', date '2030-12-31', interval '1 day') AS d;

CREATE VIEW analitica.dim_municipio AS
SELECT m.id AS municipio_id, m.codigo_ine, m.nombre AS municipio,
       pr.codigo_ine AS provincia_codigo, pr.nombre AS provincia, m.area_km2
FROM municipio m JOIN provincia pr ON pr.id = m.provincia_id;

CREATE VIEW analitica.dim_nivel AS
SELECT id AS nivel_id, codigo, nombre, prob_min, prob_max FROM nivel_riesgo;

CREATE VIEW analitica.dim_modelo AS
SELECT id AS modelo_id, nombre, entrenado_desde, entrenado_hasta, auc, recall_alto, activo
FROM modelo_version;

CREATE MATERIALIZED VIEW analitica.fact_riesgo_diario AS
SELECT to_char(p.fecha_objetivo, 'YYYYMMDD')::integer AS fecha_id,
       p.municipio_id,
       p.nivel_riesgo_id                    AS nivel_id,
       e.modelo_version_id                  AS modelo_id,
       p.probabilidad,
       coalesce(fc.focos, 0)                AS focos_reales,
       (coalesce(fc.focos, 0) > 0)          AS hubo_fuego,
       c.temp_max_c, c.humedad_min_pct, c.viento_max_kmh, c.precipitacion_mm, c.pm25_max_ugm3
FROM prediccion_riesgo p
JOIN ejecucion_pipeline e ON e.id = p.ejecucion_id
LEFT JOIN (SELECT municipio_id, fecha_local, count(*) AS focos
           FROM foco_calor WHERE municipio_id IS NOT NULL
           GROUP BY municipio_id, fecha_local) fc
       ON fc.municipio_id = p.municipio_id AND fc.fecha_local = p.fecha_objetivo
LEFT JOIN LATERAL (SELECT cd.* FROM clima_diario cd
                   WHERE cd.municipio_id = p.municipio_id AND cd.fecha = p.fecha_objetivo
                   ORDER BY (cd.tipo = 'observado') DESC, cd.emitido_en DESC
                   LIMIT 1) c ON true
WITH DATA;
CREATE UNIQUE INDEX uq_fact_riesgo ON analitica.fact_riesgo_diario (fecha_id, municipio_id);
-- Refrescar despues de cada importacion:
--   REFRESH MATERIALIZED VIEW CONCURRENTLY analitica.fact_riesgo_diario;

-- ---------------------------------------------------------------------
-- 11. Datos semilla
-- ---------------------------------------------------------------------
INSERT INTO nivel_riesgo (id, codigo, nombre, prob_min, prob_max, color_hex, dispara_alerta) VALUES
    (1, 'bajo',     'Bajo',     0.0000, 0.2500, '#2E7D32', false),
    (2, 'moderado', 'Moderado', 0.2500, 0.5000, '#F9A825', false),
    (3, 'alto',     'Alto',     0.5000, 0.7500, '#EF6C00', true),
    (4, 'extremo',  'Extremo',  0.7500, 1.0001, '#C62828', true);

INSERT INTO perfil (codigo, nombre) VALUES
    ('productor', 'Productor rural'),
    ('ciudad',    'Vecino urbano'),
    ('operador',  'Operador de emergencias');

INSERT INTO variable_modelo (codigo, nombre_legible, unidad, plantilla_texto) VALUES
    ('viento_max_kmh',        'Viento maximo',              'km/h', 'viento de {valor} km/h'),
    ('humedad_min_pct',       'Humedad minima',             '%',    'humedad de solo {valor} %'),
    ('temp_max_c',            'Temperatura maxima',         'C',    'temperatura de {valor} C'),
    ('dias_sin_lluvia',       'Dias sin lluvia',            'dias', '{valor} dias sin lluvia'),
    ('precip_30d_mm',         'Lluvia de los ultimos 30 dias', 'mm', '{valor} mm de lluvia en 30 dias'),
    ('focos_3d',              'Focos cercanos en 3 dias',   'focos','{valor} focos cerca en 3 dias'),
    ('focos_7d',              'Focos cercanos en 7 dias',   'focos','{valor} focos cerca en 7 dias'),
    ('mes',                   'Mes del anio',               NULL,   'temporada del mes {valor}'),
    ('tasa_historica_fuego',  'Historial de incendios',     '%',    'historial de fuego del {valor} % de los dias');

COMMIT;
