-- ============================================================
-- P6 - Bitacora encadenada de hallazgos: la verificacion
-- Motor: PostgreSQL
-- ------------------------------------------------------------
--     SELECT * FROM verificar_bitacora();
--
-- Solo lee. Devuelve una fila por problema y siempre un resumen al final, con
-- cuanto reviso: "0 problemas" sobre una bitacora vacia no quiere decir nada.
--
-- Lo que no detecta:
--   * que rehagan las huellas hasta el final y acomoden tambien los hallazgos y el
--     historial del P3. Para eso hace falta una referencia fuera de la base.
--   * un cambio de ida y vuelta con todas las reglas apagadas: no queda en ningun lado.
-- Cruzar la bitacora con el historial del P3 ayuda, pero no es una comprobacion
-- independiente: estan en la misma base y los maneja el mismo administrador.
-- ============================================================
CREATE OR REPLACE FUNCTION verificar_bitacora()
RETURNS TABLE(control TEXT, donde TEXT, problema TEXT) AS $$
    WITH filas AS (
        SELECT b.*,
               huella_de_fila(b)          AS recalculada,
               lag(b.fila)   OVER cadena  AS fila_previa,
               lag(b.huella) OVER cadena  AS huella_previa,
               lag(b.estado_nuevo) OVER del_hallazgo AS estado_previo
        FROM bitacora_hallazgos b
        WINDOW cadena       AS (ORDER BY b.fila),
               del_hallazgo AS (PARTITION BY b.finding_id ORDER BY b.fila)
    ),
    altas AS (
        SELECT DISTINCT ON (finding_id) * FROM filas WHERE tipo = 'alta' ORDER BY finding_id, fila
    ),
    ultimas AS (
        SELECT DISTINCT ON (finding_id) * FROM filas ORDER BY finding_id, fila DESC
    ),
    cambios AS (
        SELECT finding_id, estado_anterior, estado_nuevo, usuario, momento,
               row_number() OVER (PARTITION BY finding_id ORDER BY fila) AS vez
        FROM filas WHERE tipo = 'cambio'
    ),
    historial AS (
        SELECT finding_id, estado_anterior, estado_nuevo, cambiado_por AS usuario,
               cambiado_en AS momento,
               row_number() OVER (PARTITION BY finding_id ORDER BY historial_id) AS vez
        FROM findings_historial
    ),
    problemas AS (
        -- 1) Cada fila coincide con su huella
        SELECT 1 AS n, fila AS orden, 'fila ' || fila AS donde,
               'los datos no coinciden con la huella' AS problema
        FROM filas
        WHERE huella IS DISTINCT FROM recalculada

        UNION ALL
        -- 2) Cada fila sigue a la anterior
        SELECT 2, fila, 'fila ' || fila,
               CASE WHEN fila <> coalesce(fila_previa, 0) + 1
                    THEN format('faltan filas: antes esta la %s', coalesce(fila_previa, 0))
                    ELSE 'no sigue a la fila anterior' END
        FROM filas
        WHERE fila <> coalesce(fila_previa, 0) + 1
           OR huella_anterior IS DISTINCT FROM coalesce(huella_previa, 'inicio')

        UNION ALL
        -- 3) Los hallazgos dicen lo mismo que la bitacora
        SELECT 3, finding_id, 'hallazgo ' || finding_id,
               CASE WHEN a.finding_id IS NULL THEN 'su creacion no esta en la bitacora'
                    WHEN f.finding_id IS NULL THEN 'esta en la bitacora y ya no existe'
                    ELSE 'no coincide con la bitacora: ' || concat_ws(', ',
                        CASE WHEN f.event_id     IS DISTINCT FROM a.event_id     THEN 'evento' END,
                        CASE WHEN f.anomaly_code IS DISTINCT FROM a.anomaly_code THEN 'regla' END,
                        CASE WHEN f.control_iso  IS DISTINCT FROM a.control_iso  THEN 'control ISO' END,
                        CASE WHEN f.severidad    IS DISTINCT FROM a.severidad    THEN 'severidad' END,
                        CASE WHEN f.evidencia    IS DISTINCT FROM a.evidencia    THEN 'evidencia' END,
                        CASE WHEN f.detected_at  IS DISTINCT FROM a.detected_at  THEN 'fecha' END) END
        FROM findings f FULL JOIN altas a USING (finding_id)
        WHERE (f.event_id, f.anomaly_code, f.control_iso, f.severidad, f.evidencia, f.detected_at)
              IS DISTINCT FROM
              (a.event_id, a.anomaly_code, a.control_iso, a.severidad, a.evidencia, a.detected_at)

        UNION ALL
        SELECT 3, f.finding_id, 'hallazgo ' || f.finding_id,
               format('figura "%s" y la ultima anotacion dice "%s"', f.estado, u.estado_nuevo)
        FROM findings f JOIN ultimas u USING (finding_id)
        WHERE f.estado <> u.estado_nuevo

        UNION ALL
        -- Un cambio con la regla apagada, seguido de otro con la regla prendida: el
        -- ultimo estado coincide, pero el recorrido tiene un salto.
        SELECT 3, finding_id, 'hallazgo ' || finding_id,
               CASE WHEN tipo = 'alta' THEN format('se anoto dos veces su creacion (fila %s)', fila)
                    ELSE format('salto sin anotar: estaba "%s" y la fila %s parte de "%s"',
                                estado_previo, fila, estado_anterior) END
        FROM filas
        WHERE estado_previo IS NOT NULL
          AND estado_anterior IS DISTINCT FROM estado_previo

        UNION ALL
        SELECT 3, finding_id, 'hallazgo ' || finding_id, format('nacio "%s" y no abierto', estado_nuevo)
        FROM altas
        WHERE estado_nuevo <> 'abierto'

        UNION ALL
        SELECT 3, u.finding_id, 'hallazgo ' || u.finding_id, 'tiene cambios anotados y no existe'
        FROM ultimas u
        WHERE NOT EXISTS (SELECT 1 FROM altas a    WHERE a.finding_id = u.finding_id)
          AND NOT EXISTS (SELECT 1 FROM findings f WHERE f.finding_id = u.finding_id)

        UNION ALL
        -- El P3 anota los mismos cambios por su lado: tienen que ser los mismos, en orden.
        -- La hora la toma cada uno por separado y difiere en milesimas: se acepta
        -- hasta un segundo (docs/decisiones/0005-margen-de-un-segundo.md).
        SELECT DISTINCT 3, finding_id, 'hallazgo ' || finding_id,
               CASE WHEN (c.estado_anterior, c.estado_nuevo, c.usuario)
                         IS DISTINCT FROM (h.estado_anterior, h.estado_nuevo, h.usuario)
                    THEN 'sus cambios de estado no son los del historial del P3'
                    ELSE 'la hora de un cambio no es la del historial del P3' END
        FROM cambios c FULL JOIN historial h USING (finding_id, vez)
        WHERE (c.estado_anterior, c.estado_nuevo, c.usuario)
              IS DISTINCT FROM (h.estado_anterior, h.estado_nuevo, h.usuario)
           OR abs(extract(epoch FROM c.momento - h.momento)) > 1
    )
    SELECT control, donde, problema
    FROM (
        SELECT n, orden,
               (ARRAY['1. Huellas', '2. Cadena', '3. Hallazgos'])[n] AS control, donde, problema
        FROM problemas
        UNION ALL
        SELECT 9, 0, 'Resumen',
               format('%s filas y %s hallazgos revisados', c.filas, c.hallazgos),
               CASE WHEN c.filas = 0 AND c.hallazgos = 0 THEN 'no habia nada para revisar'
                    ELSE format('problemas: %s', c.problemas) END
        FROM (SELECT (SELECT count(*) FROM filas)     AS filas,
                     (SELECT count(*) FROM findings)  AS hallazgos,
                     (SELECT count(*) FROM problemas) AS problemas) c
    ) r
    ORDER BY n, orden, problema;
$$ LANGUAGE sql STABLE SET search_path = public, pg_temp;
