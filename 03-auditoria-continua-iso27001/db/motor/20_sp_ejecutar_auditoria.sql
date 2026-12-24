-- ============================================================
-- Motor de deteccion - Orquestadora (EPIC 3 / ISO-17)
-- ------------------------------------------------------------
-- Corre las 6 funciones de deteccion en orden y devuelve, por anomalia,
-- cuantos hallazgos NUEVOS sumo cada una en esta corrida.
--
-- Se implementa como FUNCTION que devuelve una tabla (en vez de un
-- PROCEDURE mudo) para que la corrida deje un reporte legible:
--     SELECT * FROM ejecutar_auditoria();
--
-- Es idempotente de punta a punta: cada detector usa ON CONFLICT, asi que
-- una segunda corrida devuelve 0 en todas las filas (no hay nada nuevo).
--
-- SECURITY DEFINER: corre con los permisos del duenio. Es la unica puerta por la
-- que el operador (40_rol_operador.sql) genera hallazgos: puede correr el motor,
-- pero no escribir en findings. search_path queda fijo para que nadie haga que
-- la funcion use otras tablas con el mismo nombre. datestyle tambien: la evidencia
-- escribe la fecha siempre igual (2025-02-03), sin importar como la vea cada sesion.
-- ============================================================
CREATE OR REPLACE FUNCTION ejecutar_auditoria()
RETURNS TABLE(anomalia TEXT, control_iso TEXT, hallazgos_nuevos INTEGER) AS $$
BEGIN
    RETURN QUERY SELECT 'A1'::text, 'A.5.18'::text, detectar_a1();
    RETURN QUERY SELECT 'A2'::text, 'A.8.16'::text, detectar_a2();
    RETURN QUERY SELECT 'A3'::text, 'A.8.2'::text,  detectar_a3();
    RETURN QUERY SELECT 'A4'::text, 'A.5.3'::text,  detectar_a4();
    RETURN QUERY SELECT 'A5'::text, 'A.8.2'::text,  detectar_a5();
    RETURN QUERY SELECT 'A6'::text, 'A.5.18'::text, detectar_a6();
END;
$$ LANGUAGE plpgsql SECURITY DEFINER
   SET search_path = public, pg_temp
   SET datestyle = ISO, DMY;

-- PostgreSQL deja que cualquiera ejecute una funcion nueva: aca se cierra, para
-- el motor y para cada regla suelta.
REVOKE EXECUTE ON FUNCTION
    ejecutar_auditoria(),
    detectar_a1(), detectar_a2(), detectar_a3(),
    detectar_a4(), detectar_a5(), detectar_a6()
FROM PUBLIC;
