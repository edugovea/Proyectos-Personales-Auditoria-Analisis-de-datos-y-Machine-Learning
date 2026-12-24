-- ============================================================
-- Auditoria Continua ISO 27001 - Esquema base (EPIC 1 / ISO-3)
-- Motor: PostgreSQL 16
-- Crea las 3 tablas del generador de logs sinteticos.
-- La tabla findings (motor de deteccion) se agrega en EPIC 3 / ISO-12.
-- ============================================================

-- ------------------------------------------------------------
-- 1) users : directorio de personas (dimension)
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS users (
    user_id          SERIAL PRIMARY KEY,
    username         VARCHAR(50)  NOT NULL UNIQUE,
    full_name        VARCHAR(120) NOT NULL,
    department       VARCHAR(60)  NOT NULL,
    role             VARCHAR(20)  NOT NULL      -- al comienzo del periodo (ver role_at_event)
                       CHECK (role IN ('empleado', 'supervisor', 'admin')),
    status           VARCHAR(10)  NOT NULL DEFAULT 'activo'
                       CHECK (status IN ('activo', 'baja')),
    hire_date        DATE         NOT NULL,
    termination_date DATE,
    created_at       TIMESTAMP    NOT NULL DEFAULT now(),
    -- Coherencia: si esta de baja debe tener fecha de baja, y viceversa
    CONSTRAINT chk_baja_coherente CHECK (
        (status = 'baja'   AND termination_date IS NOT NULL) OR
        (status = 'activo' AND termination_date IS NULL)
    )
);

-- ------------------------------------------------------------
-- 2) access_events : hechos de acceso (tabla grande)
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS access_events (
    event_id           BIGSERIAL PRIMARY KEY,
    user_id            INT NOT NULL REFERENCES users(user_id),
    event_ts           TIMESTAMP   NOT NULL,
    event_type         VARCHAR(30) NOT NULL
                         CHECK (event_type IN
                           ('login','logout','role_change','create_record','approve_record')),
    resource           VARCHAR(60) NOT NULL,
    transaction_id     BIGINT,                 -- agrupa create/approve de una operacion (A4)
    -- el rol que la persona tenia en ese momento; en un role_change, el rol pedido
    role_at_event      VARCHAR(20) NOT NULL
                         CHECK (role_at_event IN ('empleado','supervisor','admin')),
    approval_ticket_id VARCHAR(20),            -- ticket de aprobacion (A3); NULL = sin aprobacion
    source_ip          INET,
    success            BOOLEAN     NOT NULL    -- sin valor por defecto: hay que informarlo
);

-- Indices para acelerar las detecciones del motor (EPIC 3)
CREATE INDEX IF NOT EXISTS idx_events_user        ON access_events(user_id);
CREATE INDEX IF NOT EXISTS idx_events_ts          ON access_events(event_ts);
CREATE INDEX IF NOT EXISTS idx_events_type        ON access_events(event_type);
CREATE INDEX IF NOT EXISTS idx_events_transaction ON access_events(transaction_id);

-- Crear o aprobar exige numero de transaccion: A4 lo usa para comparar quien creo
-- con quien aprobo, y sin el dato la violacion pasaria sin que nadie la vea.
-- Va aparte para que tambien llegue a las bases creadas con una version anterior.
ALTER TABLE access_events DROP CONSTRAINT IF EXISTS chk_operacion_con_transaccion;
ALTER TABLE access_events ADD CONSTRAINT chk_operacion_con_transaccion
    CHECK (event_type NOT IN ('create_record','approve_record') OR transaction_id IS NOT NULL);

-- Si falta el resultado, la carga se rechaza. Antes se completaba con "exitoso", y un
-- intento rechazado pasaba por incumplimiento. Tambien para las bases ya creadas.
ALTER TABLE access_events ALTER COLUMN success DROP DEFAULT;

-- ------------------------------------------------------------
-- 3) expected_findings : ground truth (verdad conocida)
--    El generador registra aca cada anomalia que inyecta a proposito.
--    El motor de deteccion NO lee esta tabla; sirve para validar (ISO-29).
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS expected_findings (
    id           SERIAL PRIMARY KEY,
    event_id     BIGINT NOT NULL REFERENCES access_events(event_id),
    anomaly_code CHAR(2) NOT NULL
                   CHECK (anomaly_code IN ('A1','A2','A3','A4','A5','A6')),
    note         TEXT
);

CREATE INDEX IF NOT EXISTS idx_expected_anomaly ON expected_findings(anomaly_code);

-- ------------------------------------------------------------
-- Codigos A5/A6 (intentos rechazados), agregados en diciembre 2026.
-- CREATE TABLE IF NOT EXISTS no modifica una tabla que ya existe: estas dos
-- lineas actualizan la restriccion en bases creadas con la version anterior.
-- ------------------------------------------------------------
ALTER TABLE expected_findings DROP CONSTRAINT IF EXISTS expected_findings_anomaly_code_check;
ALTER TABLE expected_findings ADD CONSTRAINT expected_findings_anomaly_code_check
    CHECK (anomaly_code IN ('A1','A2','A3','A4','A5','A6'));
