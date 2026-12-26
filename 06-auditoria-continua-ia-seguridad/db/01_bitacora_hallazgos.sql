-- ============================================================
-- P6 - Bitacora encadenada de hallazgos: la tabla
-- Motor: PostgreSQL
-- ------------------------------------------------------------
-- Cada fila guarda su huella y la de la fila anterior. Que datos entran en la
-- huella y por que: docs/decisiones/0003-que-entra-en-la-huella.md
--
-- Este archivo crea la tabla vacia. Controla la forma de cada fila, pero no
-- calcula ni verifica las huellas.
-- ============================================================
CREATE TABLE IF NOT EXISTS bitacora_hallazgos (
    -- El orden de la cadena. No es BIGSERIAL a proposito: esa numeracion saltea
    -- numeros cuando una carga se cancela, y aca un salto tiene que ser sospechoso.
    fila            BIGINT      PRIMARY KEY CHECK (fila >= 1),
    tipo            VARCHAR(10) NOT NULL CHECK (tipo IN ('alta', 'cambio')),

    -- Sin REFERENCES a findings: si alguien borra el hallazgo, esta fila queda.
    finding_id      BIGINT      NOT NULL,

    -- Solo en un alta: como nacio el hallazgo.
    event_id        BIGINT,
    anomaly_code    CHAR(2),
    control_iso     VARCHAR(10),
    severidad       VARCHAR(10),
    evidencia       TEXT,
    detected_at     TIMESTAMP,                   -- cuando se detecto; 'momento' es cuando se anoto

    estado_anterior VARCHAR(15),                 -- vacio en un alta: no habia estado antes
    estado_nuevo    VARCHAR(15) NOT NULL,
    usuario         TEXT        NOT NULL,        -- usuario de la base, no siempre una persona
    momento         TIMESTAMP   NOT NULL,        -- hora argentina, como en el P3

    -- UNIQUE: dos filas no pueden seguir a la misma, la cadena no se bifurca.
    huella_anterior TEXT        NOT NULL UNIQUE,
    huella          TEXT        NOT NULL UNIQUE CHECK (huella ~ '^[0-9a-f]{64}$'),

    -- Un alta trae todos los datos del hallazgo; un cambio, solo los estados.
    CONSTRAINT datos_segun_tipo CHECK (
        (tipo = 'alta'
            AND num_nulls(event_id, anomaly_code, control_iso, severidad, evidencia, detected_at) = 0
            AND estado_anterior IS NULL)
        OR
        (tipo = 'cambio'
            AND num_nonnulls(event_id, anomaly_code, control_iso, severidad, evidencia, detected_at) = 0
            AND estado_anterior IS NOT NULL
            AND estado_anterior <> estado_nuevo)
    ),
    -- La primera fila no tiene anterior: lleva la palabra 'inicio'. Las demas, una huella.
    CONSTRAINT solo_la_primera_es_inicio CHECK (
        (fila = 1 AND huella_anterior = 'inicio')
        OR (fila > 1 AND huella_anterior ~ '^[0-9a-f]{64}$')
    )
);
