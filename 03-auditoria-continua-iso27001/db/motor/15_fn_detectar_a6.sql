-- ============================================================
-- Motor de deteccion - Function A6: intento de acceso de un usuario dado de baja
-- Control ISO 27001:2022  A.5.18 (Derechos de acceso) | Severidad: Alta
-- ------------------------------------------------------------
-- Regla (contrato en generador/config.py -> REGLAS_DETECCION['A6']):
--   cualquier accion RECHAZADA (success = false) cuya FECHA es posterior a la
--   baja del usuario, con las mismas dos exclusiones que A1 (login batch y logout).
--   * Es la contracara de A1: en A1 el ex empleado LO HIZO; en A6 el sistema
--     lo rechazo, pero alguien intento usar una cuenta que ya no deberia
--     usar nadie (credencial conocida, cuenta compartida o robada).
--   * Login fallido de un empleado ACTIVO -> no es hallazgo: escribir mal
--     la clave es un error comun.
--   * Login fallido el MISMO dia de la baja -> no es hallazgo (ultimo dia).
--
-- Mismo patron que el resto: FUNCTION idempotente que devuelve los nuevos.
-- ============================================================
CREATE OR REPLACE FUNCTION detectar_a6()
RETURNS INTEGER AS $$
DECLARE
    n_nuevos INTEGER;
BEGIN
    WITH nuevos AS (
        INSERT INTO findings (event_id, anomaly_code, control_iso, severidad, evidencia)
        SELECT
            e.event_id,
            'A6',
            'A.5.18',
            'Alta',
            format(
                'Usuario %s (baja el %s) INTENTO %s el %s desde %s; el sistema lo rechazo',
                u.username, u.termination_date,
                CASE e.event_type
                    WHEN 'login'          THEN 'ingresar'
                    WHEN 'create_record'  THEN 'crear la transaccion ' || e.transaction_id
                    WHEN 'approve_record' THEN 'aprobar la transaccion ' || e.transaction_id
                    WHEN 'role_change'    THEN 'cambiar a rol ' || e.role_at_event
                END,
                e.event_ts, COALESCE(host(e.source_ip), 'IP no registrada')
            )
        FROM access_events e
        JOIN users u ON u.user_id = e.user_id
        WHERE e.event_type <> 'logout'
          AND NOT e.success
          AND u.status = 'baja'
          AND e.event_ts::date > u.termination_date
          -- excluye los login batch; COALESCE: si la IP es NULL, NO los excluye
          AND NOT (e.event_type = 'login'
                   AND COALESCE(host(e.source_ip)::inet <<= inet '10.10.0.0/24', false))
        ON CONFLICT (event_id, anomaly_code) DO NOTHING
        RETURNING 1
    )
    SELECT count(*) INTO n_nuevos FROM nuevos;
    RETURN n_nuevos;
END;
$$ LANGUAGE plpgsql SET datestyle = ISO, DMY;   -- la evidencia escribe la fecha siempre igual
