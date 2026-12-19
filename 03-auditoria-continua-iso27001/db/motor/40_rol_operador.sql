-- ============================================================
-- Motor de deteccion - Rol operador (segregacion de funciones)
-- ------------------------------------------------------------
-- Quien opera el motor no deberia poder fabricar sus resultados. El duenio de
-- las tablas ('auditor') instala y mantiene; el operador trabaja los hallazgos:
--
--   SI puede : correr el motor, ver los hallazgos y cambiarles el estado.
--   NO puede : cargar hallazgos a mano, editarlos, borrarlos, escribir en la
--              bitacora, tocar los eventos de origen ni desactivar triggers.
--
-- Es un rol de grupo, sin clave: cada persona entra con su propio usuario, y
-- ese nombre queda en la bitacora. Para sumar a alguien (como administrador):
--     CREATE ROLE ana LOGIN PASSWORD '...' IN ROLE operador_auditoria;
--
-- Limite: no alcanza al duenio de las tablas, que conserva todos los permisos.
-- Idempotente: se puede volver a ejecutar sin efectos secundarios.
-- ============================================================

-- ------------------------------------------------------------
-- 1) El rol. Es del servidor, no de una base: lo comparten iso27001 e
--    iso27001_test. Crearlo requiere un administrador.
-- ------------------------------------------------------------
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'operador_auditoria') THEN
        CREATE ROLE operador_auditoria ROLE CURRENT_USER;
    END IF;
EXCEPTION WHEN insufficient_privilege THEN
    RAISE EXCEPTION 'Falta el rol operador_auditoria. Crearlo una vez con: '
        'psql -U postgres -c "CREATE ROLE operador_auditoria ROLE %;"', current_user;
END;
$$;

-- ------------------------------------------------------------
-- 2) Sus permisos: solo estos
-- ------------------------------------------------------------
GRANT SELECT ON findings, findings_historial, vw_resumen_ejecutivo, vw_detalle_hallazgos
    TO operador_auditoria;
GRANT UPDATE (estado) ON findings TO operador_auditoria;
GRANT EXECUTE ON FUNCTION ejecutar_auditoria() TO operador_auditoria;
