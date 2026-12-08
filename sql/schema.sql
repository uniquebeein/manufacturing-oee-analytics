-- Stage 1b. The clean model in schema "core": same table names as "raw", plus keys and rules.
-- DuckDB enforces PRIMARY KEY, FOREIGN KEY, NOT NULL and CHECK on insert, so a row that breaks
-- a rule cannot get in - the cleaning queries in sql/clean/ have to fix it first.

CREATE SCHEMA IF NOT EXISTS core;

-- ------------------------------------------------------------------ master data (dimensions)
CREATE TABLE core.lines (
    line_id      VARCHAR PRIMARY KEY,
    line_name    VARCHAR NOT NULL,
    process      VARCHAR
);

CREATE TABLE core.machines (
    machine_id   VARCHAR PRIMARY KEY,
    line_id      VARCHAR NOT NULL REFERENCES core.lines (line_id),
    machine_type VARCHAR NOT NULL,
    description  VARCHAR,
    install_year INTEGER CHECK (install_year BETWEEN 1990 AND 2026)
);

CREATE TABLE core.products (
    product_id   VARCHAR PRIMARY KEY,
    description  VARCHAR,
    family       VARCHAR NOT NULL,
    line_id      VARCHAR NOT NULL REFERENCES core.lines (line_id),
    nominal_mm   DECIMAL(8,4),
    lsl_mm       DECIMAL(8,4),
    usl_mm       DECIMAL(8,4),
    CHECK (lsl_mm IS NULL OR (lsl_mm < nominal_mm AND nominal_mm < usl_mm))
);

CREATE TABLE core.routings (
    product_id    VARCHAR NOT NULL REFERENCES core.products (product_id),
    machine_type  VARCHAR NOT NULL,
    ideal_cycle_s DOUBLE  NOT NULL CHECK (ideal_cycle_s > 0),
    PRIMARY KEY (product_id, machine_type)
);

CREATE TABLE core.shifts (
    shift_code        VARCHAR PRIMARY KEY,
    shift_name        VARCHAR NOT NULL,
    start_time        TIME NOT NULL,
    end_time          TIME NOT NULL,
    planned_break_min INTEGER NOT NULL
);

CREATE TABLE core.downtime_reasons (
    reason_code VARCHAR PRIMARY KEY,
    description VARCHAR,
    category    VARCHAR NOT NULL,
    loss_type   VARCHAR NOT NULL,
    is_planned  BOOLEAN NOT NULL
);

CREATE TABLE core.defect_types (
    defect_code VARCHAR PRIMARY KEY,
    description VARCHAR,
    line_id     VARCHAR REFERENCES core.lines (line_id)
);

CREATE TABLE core.suppliers (
    supplier_id   VARCHAR PRIMARY KEY,
    supplier_name VARCHAR NOT NULL,
    country       VARCHAR,
    material      VARCHAR
);

CREATE TABLE core.calendar (
    date           DATE PRIMARY KEY,
    is_working_day BOOLEAN NOT NULL,
    holiday_name   VARCHAR
);

CREATE TABLE core.material_batches (
    batch_id      VARCHAR PRIMARY KEY,
    supplier_id   VARCHAR NOT NULL REFERENCES core.suppliers (supplier_id),
    material      VARCHAR,
    received_date DATE NOT NULL,
    quantity_kg   DOUBLE CHECK (quantity_kg > 0)
);

-- ------------------------------------------------------------------ facts
-- one row = one machine in one shift
CREATE TABLE core.production_runs (
    run_id          VARCHAR PRIMARY KEY,
    machine_id      VARCHAR NOT NULL REFERENCES core.machines (machine_id),
    shift_date      DATE    NOT NULL REFERENCES core.calendar (date),
    shift_code      VARCHAR NOT NULL REFERENCES core.shifts (shift_code),
    product_id      VARCHAR NOT NULL REFERENCES core.products (product_id),
    batch_id        VARCHAR REFERENCES core.material_batches (batch_id),
    planned_minutes DOUBLE  NOT NULL CHECK (planned_minutes BETWEEN 0 AND 450),
    total_count     INTEGER NOT NULL CHECK (total_count >= 0),
    good_count      INTEGER NOT NULL CHECK (good_count >= 0),
    total_imputed   BOOLEAN NOT NULL,          -- total_count rebuilt as good + scrap
    CHECK (good_count <= total_count)
);

-- one row = one stop; every stop belongs to exactly one run (stops are cut at shift boundaries)
CREATE TABLE core.downtime_events (
    event_id       VARCHAR PRIMARY KEY,
    run_id         VARCHAR   NOT NULL REFERENCES core.production_runs (run_id),
    machine_id     VARCHAR   NOT NULL REFERENCES core.machines (machine_id),
    start_ts       TIMESTAMP NOT NULL,
    end_ts         TIMESTAMP NOT NULL,
    reason_code    VARCHAR   NOT NULL REFERENCES core.downtime_reasons (reason_code),
    duration_min   DOUBLE    NOT NULL,
    reason_missing BOOLEAN   NOT NULL,         -- operator did not enter a reason -> UNKNOWN
    CHECK (end_ts > start_ts)
);

CREATE TABLE core.scrap (
    run_id      VARCHAR NOT NULL REFERENCES core.production_runs (run_id),
    defect_code VARCHAR NOT NULL REFERENCES core.defect_types (defect_code),
    scrap_qty   INTEGER NOT NULL CHECK (scrap_qty > 0),
    PRIMARY KEY (run_id, defect_code)
);

-- SPC: subgroups of 5 consecutive parts, critical diameter on the grinders
CREATE TABLE core.measurements (
    measurement_id BIGINT PRIMARY KEY,
    machine_id     VARCHAR   NOT NULL REFERENCES core.machines (machine_id),
    run_id         VARCHAR   NOT NULL REFERENCES core.production_runs (run_id),
    measured_ts    TIMESTAMP NOT NULL,
    subgroup_id    VARCHAR   NOT NULL,
    characteristic VARCHAR   NOT NULL,
    value_mm       DOUBLE    NOT NULL CHECK (value_mm BETWEEN 1 AND 100),
    unit_fixed     BOOLEAN   NOT NULL          -- value was exported in micrometres
);
