-- 001: dos tipos de riesgo (CU-01, CU-02, CU-03, CU-07)
--   propagacion: el municipio tuvo focos en d-2..d -> el modelo estima si el fuego sigue.
--   inicio:      sin focos en d-2..d -> el modelo estima si aparece fuego nuevo. Su probabilidad
--                es mucho mas baja, por eso tiene umbrales propios y nunca llega a "extremo".
-- Se aplica sobre una BD creada con db/alerta_chaqueo.sql:
--   psql "$DATABASE_URL" -f db/migrations/001_tipo_riesgo.sql
-- Se puede correr mas de una vez.

BEGIN;

-- 1. Tipo de riesgo en cada prediccion
ALTER TABLE prediccion_riesgo
    ADD COLUMN IF NOT EXISTS tipo_riesgo varchar(12) NOT NULL DEFAULT 'propagacion';
ALTER TABLE prediccion_riesgo DROP CONSTRAINT IF EXISTS ck_prediccion_tipo;
ALTER TABLE prediccion_riesgo
    ADD CONSTRAINT ck_prediccion_tipo CHECK (tipo_riesgo IN ('propagacion', 'inicio'));

-- 2. Umbrales propios del tipo "inicio" (nulos = ese nivel no existe para el inicio)
ALTER TABLE nivel_riesgo
    ADD COLUMN IF NOT EXISTS prob_min_inicio numeric(5,4),
    ADD COLUMN IF NOT EXISTS prob_max_inicio numeric(5,4);
ALTER TABLE nivel_riesgo DROP CONSTRAINT IF EXISTS ck_nivel_rango_inicio;
ALTER TABLE nivel_riesgo
    ADD CONSTRAINT ck_nivel_rango_inicio CHECK (
        (prob_min_inicio IS NULL) = (prob_max_inicio IS NULL)
        AND (prob_min_inicio IS NULL OR
             (prob_min_inicio >= 0 AND prob_min_inicio < prob_max_inicio AND prob_max_inicio <= 1.0001)));

UPDATE nivel_riesgo SET prob_min_inicio = 0.0000, prob_max_inicio = 0.1200 WHERE id = 1;   -- bajo
UPDATE nivel_riesgo SET prob_min_inicio = 0.1200, prob_max_inicio = 0.2500 WHERE id = 2;   -- moderado
UPDATE nivel_riesgo SET prob_min_inicio = 0.2500, prob_max_inicio = 1.0001 WHERE id = 3;   -- alto
UPDATE nivel_riesgo SET prob_min_inicio = NULL,   prob_max_inicio = NULL   WHERE id = 4;   -- extremo

-- 3. Nivel que corresponde a una probabilidad, segun el tipo de riesgo
DROP FUNCTION IF EXISTS fn_nivel_de(numeric);
CREATE OR REPLACE FUNCTION fn_nivel_de(p numeric, tipo varchar DEFAULT 'propagacion') RETURNS smallint
LANGUAGE sql STABLE AS $$
    SELECT id FROM nivel_riesgo
    WHERE CASE WHEN tipo = 'inicio' THEN p >= prob_min_inicio AND p < prob_max_inicio
               ELSE p >= prob_min AND p < prob_max END
    ORDER BY id LIMIT 1
$$;

CREATE OR REPLACE FUNCTION tg_prediccion_nivel() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    NEW.nivel_riesgo_id := fn_nivel_de(NEW.probabilidad, NEW.tipo_riesgo);
    IF NEW.nivel_riesgo_id IS NULL THEN
        RAISE EXCEPTION 'No hay nivel_riesgo para la probabilidad % (tipo %)', NEW.probabilidad, NEW.tipo_riesgo;
    END IF;
    NEW.actualizado_en := now();
    RETURN NEW;
END $$;

DROP TRIGGER IF EXISTS trg_prediccion_nivel ON prediccion_riesgo;
CREATE TRIGGER trg_prediccion_nivel
    BEFORE INSERT OR UPDATE OF probabilidad, tipo_riesgo ON prediccion_riesgo
    FOR EACH ROW EXECUTE FUNCTION tg_prediccion_nivel();

-- 4. La vista del mapa expone el tipo (la columna nueva va al final, como exige CREATE OR REPLACE)
CREATE OR REPLACE VIEW v_mapa_riesgo AS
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
       m.geom,
       p.tipo_riesgo
FROM prediccion_riesgo p
JOIN municipio m           ON m.id = p.municipio_id
JOIN provincia pr          ON pr.id = m.provincia_id
JOIN nivel_riesgo n        ON n.id = p.nivel_riesgo_id
JOIN ejecucion_pipeline e  ON e.id = p.ejecucion_id
WHERE m.activo;

COMMIT;
