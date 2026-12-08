-- Stage 1a. Load the MES export as it is into schema "raw".
-- Types are explicit: an export must never silently change type because of one bad value.
-- {raw_dir} is replaced by scripts/build_db.py.

CREATE SCHEMA IF NOT EXISTS raw;

CREATE OR REPLACE TABLE raw.lines AS
SELECT * FROM read_csv('{raw_dir}/lines.csv', header = true,
    columns = {'line_id': 'VARCHAR', 'line_name': 'VARCHAR', 'process': 'VARCHAR'});

CREATE OR REPLACE TABLE raw.machines AS
SELECT * FROM read_csv('{raw_dir}/machines.csv', header = true,
    columns = {'machine_id': 'VARCHAR', 'line_id': 'VARCHAR', 'machine_type': 'VARCHAR',
               'description': 'VARCHAR', 'install_year': 'INTEGER'});

CREATE OR REPLACE TABLE raw.products AS
SELECT * FROM read_csv('{raw_dir}/products.csv', header = true,
    columns = {'product_id': 'VARCHAR', 'description': 'VARCHAR', 'family': 'VARCHAR', 'line_id': 'VARCHAR',
               'nominal_mm': 'DECIMAL(8,4)', 'lsl_mm': 'DECIMAL(8,4)', 'usl_mm': 'DECIMAL(8,4)'});

CREATE OR REPLACE TABLE raw.routings AS
SELECT * FROM read_csv('{raw_dir}/routings.csv', header = true,
    columns = {'product_id': 'VARCHAR', 'machine_type': 'VARCHAR', 'ideal_cycle_s': 'DOUBLE'});

CREATE OR REPLACE TABLE raw.shifts AS
SELECT * FROM read_csv('{raw_dir}/shifts.csv', header = true,
    columns = {'shift_code': 'VARCHAR', 'shift_name': 'VARCHAR', 'start_time': 'TIME', 'end_time': 'TIME',
               'planned_break_min': 'INTEGER'});

CREATE OR REPLACE TABLE raw.downtime_reasons AS
SELECT * FROM read_csv('{raw_dir}/downtime_reasons.csv', header = true,
    columns = {'reason_code': 'VARCHAR', 'description': 'VARCHAR', 'category': 'VARCHAR',
               'loss_type': 'VARCHAR', 'is_planned': 'BOOLEAN'});

CREATE OR REPLACE TABLE raw.defect_types AS
SELECT * FROM read_csv('{raw_dir}/defect_types.csv', header = true,
    columns = {'defect_code': 'VARCHAR', 'description': 'VARCHAR', 'line_id': 'VARCHAR'});

CREATE OR REPLACE TABLE raw.suppliers AS
SELECT * FROM read_csv('{raw_dir}/suppliers.csv', header = true,
    columns = {'supplier_id': 'VARCHAR', 'supplier_name': 'VARCHAR', 'country': 'VARCHAR', 'material': 'VARCHAR'});

CREATE OR REPLACE TABLE raw.calendar AS
SELECT * FROM read_csv('{raw_dir}/calendar.csv', header = true,
    columns = {'date': 'DATE', 'is_working_day': 'BOOLEAN', 'holiday_name': 'VARCHAR'});

CREATE OR REPLACE TABLE raw.material_batches AS
SELECT * FROM read_csv('{raw_dir}/material_batches.csv', header = true,
    columns = {'batch_id': 'VARCHAR', 'supplier_id': 'VARCHAR', 'material': 'VARCHAR',
               'received_date': 'DATE', 'quantity_kg': 'DOUBLE'});

CREATE OR REPLACE TABLE raw.production_runs AS
SELECT * FROM read_csv('{raw_dir}/production_runs.csv', header = true,
    columns = {'run_id': 'VARCHAR', 'machine_id': 'VARCHAR', 'shift_date': 'DATE', 'shift_code': 'VARCHAR',
               'product_id': 'VARCHAR', 'batch_id': 'VARCHAR', 'planned_minutes': 'DOUBLE',
               'total_count': 'INTEGER', 'good_count': 'INTEGER'});

CREATE OR REPLACE TABLE raw.downtime_events AS
SELECT * FROM read_csv('{raw_dir}/downtime_events.csv', header = true,
    columns = {'event_id': 'VARCHAR', 'machine_id': 'VARCHAR', 'start_ts': 'TIMESTAMP', 'end_ts': 'TIMESTAMP',
               'reason_code': 'VARCHAR'});

CREATE OR REPLACE TABLE raw.scrap AS
SELECT * FROM read_csv('{raw_dir}/scrap.csv', header = true,
    columns = {'run_id': 'VARCHAR', 'defect_code': 'VARCHAR', 'scrap_qty': 'INTEGER'});

CREATE OR REPLACE TABLE raw.measurements AS
SELECT * FROM read_csv('{raw_dir}/measurements.csv', header = true,
    columns = {'measurement_id': 'BIGINT', 'machine_id': 'VARCHAR', 'run_id': 'VARCHAR',
               'measured_ts': 'TIMESTAMP', 'subgroup_id': 'VARCHAR', 'characteristic': 'VARCHAR',
               'value_mm': 'DOUBLE'});
