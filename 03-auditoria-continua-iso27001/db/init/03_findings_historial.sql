-- ============================================================
-- Auditoria Continua ISO 27001 - Bitacora de cambios de estado
-- Motor: PostgreSQL
-- ------------------------------------------------------------
-- Los triggers de 02_findings.sql IMPIDEN borrar un hallazgo o alterar su
-- evidencia, pero dejan cambiar el 'estado' (abierto -> en_revision ->
-- cerrado / falso_positivo). Sin registro, marcar un hallazgo como
-- falso positivo seria una forma de esconderlo sin dejar rastro.
--
-- Esta bitacora REGISTRA cada cambio de estado: quien lo hizo (usuario de la
-- base), cuando, el estado anterior y el nuevo. La bitacora tambien es
-- inmutable: no se pueden borrar ni editar sus filas, ni vaciar la tabla.
-- Tampoco se pueden agregar filas a mano: solo las escribe el trigger.
--
-- Idempotente: se puede volver a ejecutar sin efectos secundarios.
-- ============================================================

-- ------------------------------------------------------------
-- 1) Tabla de historial
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS findings_historial (
    historial_id    BIGSERIAL   PRIMARY KEY,
    finding_id      BIGINT      NOT NULL REFERENCES findings(finding_id),
    estado_anterior VARCHAR(15) NOT NULL,
    estado_nuevo    VARCHAR(15) NOT NULL,
    cambiado_por    TEXT        NOT NULL DEFAULT current_user,
    cambiado_en     TIMESTAMP   NOT NULL         -- hora argentina (ver el DEFAULT, abajo)
);

-- Hora del momento exacto y zona escrita, igual que findings.detected_at: no
-- depende de cuando empezo la transaccion ni de la zona de la sesion.
ALTER TABLE findings_historial ALTER COLUMN cambiado_en
    SET DEFAULT (clock_timestamp() AT TIME ZONE 'America/Argentina/Buenos_Aires');

CREATE INDEX IF NOT EXISTS idx_historial_finding ON findings_historial(finding_id);

-- ------------------------------------------------------------
-- 2) Registro automatico: cada cambio de estado deja una fila
--    (si el UPDATE no cambia el estado, no se registra nada)
--    SECURITY DEFINER: escribe con los permisos del duenio, asi quien cambia el
--    estado no necesita permiso para escribir en la bitacora. Por eso se anota
--    session_user (quien entro a la base): current_user seria siempre el duenio.
-- ------------------------------------------------------------
CREATE OR REPLACE FUNCTION trg_findings_registrar_estado()
RETURNS TRIGGER AS $$
BEGIN
    INSERT INTO findings_historial (finding_id, estado_anterior, estado_nuevo, cambiado_por)
    VALUES (OLD.finding_id, OLD.estado, NEW.estado, session_user);
    RETURN NEW;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER SET search_path = public, pg_temp;

DROP TRIGGER IF EXISTS findings_registrar_estado ON findings;
CREATE TRIGGER findings_registrar_estado
    AFTER UPDATE OF estado ON findings
    FOR EACH ROW
    WHEN (OLD.estado IS DISTINCT FROM NEW.estado)
    EXECUTE FUNCTION trg_findings_registrar_estado();

-- ------------------------------------------------------------
-- 3) La bitacora es inmutable: sin UPDATE, DELETE ni TRUNCATE
-- ------------------------------------------------------------
CREATE OR REPLACE FUNCTION trg_historial_inmutable()
RETURNS TRIGGER AS $$
BEGIN
    RAISE EXCEPTION 'Bitacora inmutable: no se puede % en findings_historial.', TG_OP;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS historial_inmutable ON findings_historial;
CREATE TRIGGER historial_inmutable
    BEFORE UPDATE OR DELETE ON findings_historial
    FOR EACH ROW
    EXECUTE FUNCTION trg_historial_inmutable();

DROP TRIGGER IF EXISTS historial_no_truncate ON findings_historial;
CREATE TRIGGER historial_no_truncate
    BEFORE TRUNCATE ON findings_historial
    FOR EACH STATEMENT
    EXECUTE FUNCTION trg_historial_inmutable();

-- ------------------------------------------------------------
-- 4) Sin registros a mano: una fila solo entra por un cambio de estado real
--    pg_trigger_depth() cuenta los triggers anidados. Vale 1 cuando alguien
--    hace un INSERT directo (solo corre este trigger) y 2 cuando la fila la
--    escribe findings_registrar_estado (un trigger dentro de otro).
-- ------------------------------------------------------------
CREATE OR REPLACE FUNCTION trg_historial_solo_automatico()
RETURNS TRIGGER AS $$
BEGIN
    IF pg_trigger_depth() < 2 THEN
        RAISE EXCEPTION
            'Bitacora automatica: no se pueden agregar registros a mano en findings_historial.';
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS historial_solo_automatico ON findings_historial;
CREATE TRIGGER historial_solo_automatico
    BEFORE INSERT ON findings_historial
    FOR EACH ROW
    EXECUTE FUNCTION trg_historial_solo_automatico();
