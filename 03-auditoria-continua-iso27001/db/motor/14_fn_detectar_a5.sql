-- ============================================================
-- Motor de deteccion - Function A5: intento de escalamiento rechazado
-- Control ISO 27001:2022  A.8.2 (Derechos de acceso privilegiado) | Severidad: Alta
-- ------------------------------------------------------------
-- Regla (contrato en generador/config.py -> REGLAS_DETECCION['A5']):
--   evento role_change FALLIDO (success = false) hacia 'admin' y sin
--   approval_ticket_id (sin ninguna letra ni numero cuenta como ausente, igual que A3).
--   * Es la contracara de A3: en A3 el cambio OCURRIO (incumplimiento
--     consumado); en A5 el sistema lo FRENO. El control funciono, pero
--     alguien intento obtener privilegios sin autorizacion: hay que
--     investigar quien y por que.
--   * role_at_event guarda el rol SOLICITADO (el cambio no se concreto).
--   * Intento fallido CON ticket -> falla tecnica de un cambio autorizado.
--   * Intento fallido a supervisor -> fuera de la regla, igual que A3.
--
-- Mismo patron que el resto: FUNCTION idempotente que devuelve los nuevos.
-- ============================================================
CREATE OR REPLACE FUNCTION detectar_a5()
RETURNS INTEGER AS $$
DECLARE
    n_nuevos INTEGER;
BEGIN
    WITH nuevos AS (
        INSERT INTO findings (event_id, anomaly_code, control_iso, severidad, evidencia)
        SELECT
            e.event_id,
            'A5',
            'A.8.2',
            'Alta',
            format(
                'Usuario %s INTENTO pasar a rol admin SIN ticket de aprobacion el %s; el sistema lo rechazo',
                u.username, e.event_ts
            )
        FROM access_events e
        JOIN users u ON u.user_id = e.user_id
        WHERE e.event_type = 'role_change'
          AND e.role_at_event = 'admin'
          AND NOT e.success
          AND COALESCE(e.approval_ticket_id, '') !~ '[[:alnum:]]'  -- ni una letra ni un numero
        ON CONFLICT (event_id, anomaly_code) DO NOTHING
        RETURNING 1
    )
    SELECT count(*) INTO n_nuevos FROM nuevos;
    RETURN n_nuevos;
END;
$$ LANGUAGE plpgsql SET datestyle = ISO, DMY;   -- la evidencia escribe la fecha siempre igual
