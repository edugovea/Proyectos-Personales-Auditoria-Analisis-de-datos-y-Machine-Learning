-- ============================================================
-- Auditoria Continua ISO 27001 - Tabla findings + inmutabilidad (EPIC 3 / ISO-12)
-- Motor: PostgreSQL
-- ------------------------------------------------------------
-- findings es la SALIDA del motor de deteccion: un registro por hallazgo,
-- con trazabilidad al evento que lo origino, control ISO, severidad y evidencia.
-- Como es un registro de auditoria, se protege su INMUTABILIDAD:
--   * no se puede ELIMINAR un hallazgo,
--   * no se puede MODIFICAR la evidencia (solo avanza su 'estado' de tratamiento),
--   * no se puede TRUNCATE la tabla,
--   * no se puede CARGAR un hallazgo ya cerrado ni con otra fecha.
-- ============================================================

-- ------------------------------------------------------------
-- 1) Tabla findings
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS findings (
    finding_id   BIGSERIAL PRIMARY KEY,
    event_id     BIGINT      NOT NULL REFERENCES access_events(event_id),
    anomaly_code CHAR(2)     NOT NULL
                   CHECK (anomaly_code IN ('A1','A2','A3','A4','A5','A6')),
    control_iso  VARCHAR(10) NOT NULL,           -- ej: A.5.18 (snapshot al detectar)
    severidad    VARCHAR(10) NOT NULL
                   CHECK (severidad IN ('Baja','Media','Alta','Critica')),
    evidencia    TEXT        NOT NULL,           -- por que se marco: dato concreto del evento
    estado       VARCHAR(15) NOT NULL DEFAULT 'abierto'
                   CHECK (estado IN ('abierto','en_revision','cerrado','falso_positivo')),
    detected_at  TIMESTAMP   NOT NULL,           -- hora argentina; la pone el trigger de alta
    -- Idempotencia: un mismo evento no se marca dos veces con el mismo codigo.
    -- Permite que el motor corra muchas veces con INSERT ... ON CONFLICT DO NOTHING.
    CONSTRAINT uq_finding UNIQUE (event_id, anomaly_code)
);

-- Sin DEFAULT: la fecha la escribe el trigger findings_nace_abierto (punto 4) y
-- asi se puede rechazar cualquier otra. En bases anteriores, esto quita el viejo.
ALTER TABLE findings ALTER COLUMN detected_at DROP DEFAULT;

CREATE INDEX IF NOT EXISTS idx_findings_anomaly  ON findings(anomaly_code);
CREATE INDEX IF NOT EXISTS idx_findings_severidad ON findings(severidad);
CREATE INDEX IF NOT EXISTS idx_findings_estado    ON findings(estado);

-- ------------------------------------------------------------
-- Codigos A5/A6 (intentos rechazados), agregados en diciembre 2026.
-- CREATE TABLE IF NOT EXISTS no modifica una tabla que ya existe: estas dos
-- lineas actualizan la restriccion en bases creadas con la version anterior.
-- ------------------------------------------------------------
ALTER TABLE findings DROP CONSTRAINT IF EXISTS findings_anomaly_code_check;
ALTER TABLE findings ADD CONSTRAINT findings_anomaly_code_check
    CHECK (anomaly_code IN ('A1','A2','A3','A4','A5','A6'));

-- ------------------------------------------------------------
-- 2) Trigger de inmutabilidad a nivel FILA (UPDATE / DELETE)
--    - DELETE: prohibido siempre.
--    - UPDATE: solo se permite cambiar 'estado' (flujo de tratamiento del hallazgo).
--      Cualquier cambio en columnas forenses se rechaza.
-- ------------------------------------------------------------
CREATE OR REPLACE FUNCTION trg_findings_inmutable()
RETURNS TRIGGER AS $$
BEGIN
    IF TG_OP = 'DELETE' THEN
        RAISE EXCEPTION
            'Hallazgo inmutable: no se puede eliminar (finding_id=%).', OLD.finding_id;
    END IF;

    -- TG_OP = 'UPDATE': comparamos columnas forenses (IS DISTINCT FROM cubre NULLs)
    IF NEW.finding_id   IS DISTINCT FROM OLD.finding_id
       OR NEW.event_id     IS DISTINCT FROM OLD.event_id
       OR NEW.anomaly_code IS DISTINCT FROM OLD.anomaly_code
       OR NEW.control_iso  IS DISTINCT FROM OLD.control_iso
       OR NEW.severidad    IS DISTINCT FROM OLD.severidad
       OR NEW.evidencia    IS DISTINCT FROM OLD.evidencia
       OR NEW.detected_at  IS DISTINCT FROM OLD.detected_at THEN
        RAISE EXCEPTION
            'Hallazgo inmutable: solo se permite modificar la columna estado (finding_id=%).',
            OLD.finding_id;
    END IF;

    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS findings_inmutable ON findings;
CREATE TRIGGER findings_inmutable
    BEFORE UPDATE OR DELETE ON findings
    FOR EACH ROW
    EXECUTE FUNCTION trg_findings_inmutable();

-- ------------------------------------------------------------
-- 3) Trigger de inmutabilidad a nivel SENTENCIA (TRUNCATE)
--    Los triggers de fila NO se disparan con TRUNCATE; hace falta uno aparte.
-- ------------------------------------------------------------
CREATE OR REPLACE FUNCTION trg_findings_no_truncate()
RETURNS TRIGGER AS $$
BEGIN
    RAISE EXCEPTION 'Hallazgo inmutable: la tabla findings no admite TRUNCATE.';
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS findings_no_truncate ON findings;
CREATE TRIGGER findings_no_truncate
    BEFORE TRUNCATE ON findings
    FOR EACH STATEMENT
    EXECUTE FUNCTION trg_findings_no_truncate();

-- ------------------------------------------------------------
-- 4) Trigger de alta (INSERT): todo hallazgo nace 'abierto' y con la fecha actual
--    La bitacora registra cambios de estado. Un hallazgo que naciera 'cerrado' o
--    'falso_positivo' no dejaria rastro, y por uq_finding taparia al que despues
--    quisiera cargar el motor.
--
--    La hora es clock_timestamp(), la del momento exacto. now() es la hora en que
--    empezo la transaccion: dejandola abierta, se podia registrar algo como si
--    hubiera pasado antes. La zona va escrita porque la de la sesion la elige
--    cualquier usuario (SET TIME ZONE) y corre la fecha hasta 7 dias.
-- ------------------------------------------------------------
CREATE OR REPLACE FUNCTION trg_findings_nace_abierto()
RETURNS TRIGGER AS $$
BEGIN
    IF NEW.estado IS DISTINCT FROM 'abierto' THEN
        RAISE EXCEPTION
            'Todo hallazgo nace abierto: no se puede cargar como "%" (event_id=%).',
            NEW.estado, NEW.event_id;
    END IF;
    IF NEW.detected_at IS NOT NULL THEN
        RAISE EXCEPTION
            'La fecha de deteccion la pone la base: no se puede cargar otra (event_id=%).',
            NEW.event_id;
    END IF;
    NEW.detected_at := clock_timestamp() AT TIME ZONE 'America/Argentina/Buenos_Aires';
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS findings_nace_abierto ON findings;
CREATE TRIGGER findings_nace_abierto
    BEFORE INSERT ON findings
    FOR EACH ROW
    EXECUTE FUNCTION trg_findings_nace_abierto();
