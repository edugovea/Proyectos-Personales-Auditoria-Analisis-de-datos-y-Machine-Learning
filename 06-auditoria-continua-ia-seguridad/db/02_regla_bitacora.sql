-- ============================================================
-- P6 - Bitacora encadenada de hallazgos: la regla que la llena
-- Motor: PostgreSQL
-- ------------------------------------------------------------
-- Cada hallazgo nuevo y cada cambio de estado agregan una fila, con su huella.
-- Necesita las tablas del P3 (findings) y 01_bitacora_hallazgos.sql.
--
-- Solo anota lo que pasa desde que se instala: va antes de correr el motor.
-- El duenio de la base la puede apagar. Eso no lo evita: lo tiene que detectar
-- la verificacion, comparando los hallazgos con la bitacora.
-- ============================================================

-- ------------------------------------------------------------
-- 0) Si ya hay hallazgos sin anotar, no se instala: la verificacion los daria por
--    sospechosos sin que nadie haya hecho nada.
-- ------------------------------------------------------------
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM findings) AND NOT EXISTS (SELECT 1 FROM bitacora_hallazgos) THEN
        RAISE EXCEPTION 'Ya hay hallazgos sin anotar: instalar la bitacora antes de correr el motor.';
    END IF;
END $$;

-- ------------------------------------------------------------
-- 1) La huella de una fila
--    Aparte, para que la regla y la verificacion usen la misma cuenta.
--    Entran todas las columnas menos la propia huella. Se arma una lista JSON y no
--    un texto con separadores: asi no se confunden un dato vacio con uno que falta,
--    ni un separador con uno escrito dentro de la evidencia.
-- ------------------------------------------------------------
CREATE OR REPLACE FUNCTION huella_de_fila(b bitacora_hallazgos)
RETURNS TEXT AS $$
    SELECT encode(sha256(convert_to(json_build_array(
        b.huella_anterior, b.fila, b.tipo, b.finding_id,
        b.event_id, b.anomaly_code, b.control_iso, b.severidad, b.evidencia, b.detected_at,
        b.estado_anterior, b.estado_nuevo, b.usuario, b.momento
    )::text, 'UTF8')), 'hex');
$$ LANGUAGE sql STABLE;

-- ------------------------------------------------------------
-- 2) La regla
--    SECURITY DEFINER: escribe con los permisos del duenio, asi quien cambia un
--    estado no necesita permiso sobre la bitacora. Por eso anota session_user, quien
--    entro a la base: current_user seria siempre el duenio.
-- ------------------------------------------------------------
CREATE OR REPLACE FUNCTION trg_anotar_en_bitacora()
RETURNS TRIGGER AS $$
DECLARE
    ultima bitacora_hallazgos;
    nueva  bitacora_hallazgos;
BEGIN
    -- El turno, antes de leer la ultima fila: dos cambios a la vez leerian la misma.
    -- Se puede seguir leyendo la bitacora. Se libera solo cuando termina la operacion.
    LOCK TABLE bitacora_hallazgos IN SHARE ROW EXCLUSIVE MODE;

    SELECT * INTO ultima FROM bitacora_hallazgos ORDER BY fila DESC LIMIT 1;

    nueva.fila            := coalesce(ultima.fila, 0) + 1;
    nueva.huella_anterior := coalesce(ultima.huella, 'inicio');
    nueva.finding_id      := NEW.finding_id;
    nueva.estado_nuevo    := NEW.estado;
    nueva.usuario         := session_user;
    -- La hora, despues del turno: si no, una fila podria ser anterior a la de antes.
    nueva.momento         := clock_timestamp() AT TIME ZONE 'America/Argentina/Buenos_Aires';

    IF TG_OP = 'INSERT' THEN
        nueva.tipo         := 'alta';
        nueva.event_id     := NEW.event_id;
        nueva.anomaly_code := NEW.anomaly_code;
        nueva.control_iso  := NEW.control_iso;
        nueva.severidad    := NEW.severidad;
        nueva.evidencia    := NEW.evidencia;
        nueva.detected_at  := NEW.detected_at;
    ELSE
        nueva.tipo            := 'cambio';
        nueva.estado_anterior := OLD.estado;
    END IF;

    nueva.huella := huella_de_fila(nueva);
    INSERT INTO bitacora_hallazgos SELECT nueva.*;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER SET search_path = public, pg_temp;

-- ------------------------------------------------------------
-- 3) Cuando se dispara. AFTER: anota lo que quedo guardado. Si no puede anotar, la
--    operacion se cancela entera: no hay cambio sin rastro.
-- ------------------------------------------------------------
DROP TRIGGER IF EXISTS bitacora_alta ON findings;
CREATE TRIGGER bitacora_alta
    AFTER INSERT ON findings
    FOR EACH ROW
    EXECUTE FUNCTION trg_anotar_en_bitacora();

DROP TRIGGER IF EXISTS bitacora_cambio ON findings;
CREATE TRIGGER bitacora_cambio
    AFTER UPDATE OF estado ON findings
    FOR EACH ROW
    WHEN (OLD.estado IS DISTINCT FROM NEW.estado)
    EXECUTE FUNCTION trg_anotar_en_bitacora();
