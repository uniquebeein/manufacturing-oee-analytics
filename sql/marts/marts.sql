-- Stage 3. Marts for Tableau Public: flat tables, exported to data/marts/*.csv
-- (Tableau Public reads files, not databases). Every table carries its own dimensions,
-- so each dashboard sheet works from a single CSV without joins or blending.
-- Ratios (OEE, availability, ...) are NOT stored: Tableau computes them as SUM()/SUM()
-- from the additive minutes, exactly like sql/analysis/02_oee.sql.

CREATE SCHEMA IF NOT EXISTS mart;

-- one row per run (machine x shift): the OEE time model, for the OEE overview
CREATE OR REPLACE VIEW mart.runs AS
SELECT
    t.run_id,
    t.shift_date,
    t.week_start,
    t.month_start,
    t.weekday,
    t.shift_code,
    s.shift_name,
    t.line_id,
    l.line_name,
    t.machine_id,
    t.machine_type,
    t.product_id,
    t.batch_id,
    b.supplier_id,
    ROUND(t.planned_min, 2)                  AS planned_min,
    ROUND(t.run_min, 2)                      AS run_min,
    ROUND(t.net_run_min, 2)                  AS net_run_min,
    ROUND(t.fully_productive_min, 2)         AS fully_productive_min,
    ROUND(t.breakdown_loss_min, 2)           AS breakdown_loss_min,
    ROUND(t.setup_loss_min, 2)               AS setup_loss_min,
    ROUND(t.minor_stop_loss_min, 2)          AS minor_stop_loss_min,
    ROUND(t.unknown_stop_loss_min, 2)        AS unknown_stop_loss_min,
    ROUND(t.speed_loss_min, 2)               AS speed_loss_min,
    ROUND(t.quality_loss_min, 2)             AS quality_loss_min,
    t.total_count,
    t.good_count,
    t.scrap_count,
    COALESCE(d.scrap_qty, 0)                 AS diameter_scrap
FROM analysis.run_time_model AS t
JOIN core.shifts AS s USING (shift_code)
JOIN core.lines AS l USING (line_id)
LEFT JOIN core.material_batches AS b USING (batch_id)
LEFT JOIN core.scrap AS d ON d.run_id = t.run_id AND d.defect_code = 'DIM_OOT';

-- run x loss in long format: "where does planned time go" by any filter
CREATE OR REPLACE VIEW mart.losses AS
SELECT
    t.run_id, t.shift_date, t.month_start, s.shift_name, t.line_id, t.machine_id,
    l.step, l.loss_group, l.loss,
    ROUND(l.minutes, 3)                      AS minutes
FROM analysis.run_time_model AS t
JOIN core.shifts AS s USING (shift_code)
CROSS JOIN LATERAL (VALUES
    (1, 'Availability', 'Equipment failure',      t.breakdown_loss_min),
    (2, 'Availability', 'Setup and adjustments',  t.setup_loss_min),
    (3, 'Availability', 'Idling and minor stops', t.minor_stop_loss_min),
    (4, 'Availability', 'Stops without a reason', t.unknown_stop_loss_min),
    (5, 'Performance',  'Reduced speed',          t.speed_loss_min),
    (CASE WHEN t.starts_with_setup THEN 6 ELSE 7 END, 'Quality',
                    CASE WHEN t.starts_with_setup THEN 'Start-up rejects' ELSE 'Process defects' END,
                                                  t.quality_loss_min),
    (8, 'Result',       'Fully productive time',  t.fully_productive_min)
) AS l(step, loss_group, loss, minutes);

-- one row per unplanned stop: Pareto, changeovers, weekly stops
CREATE OR REPLACE VIEW mart.stops AS
SELECT
    e.event_id,
    e.run_id,
    r.shift_date,
    DATE_TRUNC('week', r.shift_date)::DATE   AS week_start,
    DATE_TRUNC('month', r.shift_date)::DATE  AS month_start,
    DAYNAME(r.shift_date)                    AS weekday,
    s.shift_name,
    m.line_id,
    e.machine_id,
    e.start_ts,
    e.end_ts,
    e.duration_min,
    e.reason_code,
    dr.description                           AS reason,
    dr.category,
    dr.loss_type
FROM core.downtime_events AS e
JOIN core.production_runs AS r USING (run_id)
JOIN core.shifts AS s ON s.shift_code = r.shift_code
JOIN core.machines AS m ON m.machine_id = e.machine_id
JOIN core.downtime_reasons AS dr USING (reason_code)
WHERE NOT dr.is_planned;

-- MTBF / MTTR per machine (small, pre-aggregated: needs the glued failures)
CREATE OR REPLACE VIEW mart.reliability AS
SELECT
    machine_id, line_id, failures,
    ROUND(operating_hours, 1)                AS operating_hours,
    ROUND(mtbf_hours, 1)                     AS mtbf_hours,
    ROUND(mttr_min, 1)                       AS mttr_min,
    ROUND(longest_repair_min, 1)             AS longest_repair_min
FROM analysis.reliability_by_machine;

-- scrapped parts per run and defect
CREATE OR REPLACE VIEW mart.scrap AS
SELECT
    sc.run_id, r.shift_date,
    DATE_TRUNC('month', r.shift_date)::DATE  AS month_start,
    sh.shift_name, m.line_id, r.machine_id, r.product_id,
    sc.defect_code, d.description            AS defect,
    sc.scrap_qty,
    r.batch_id, b.supplier_id
FROM core.scrap AS sc
JOIN core.production_runs AS r USING (run_id)
JOIN core.shifts AS sh ON sh.shift_code = r.shift_code
JOIN core.machines AS m ON m.machine_id = r.machine_id
JOIN core.defect_types AS d USING (defect_code)
LEFT JOIN core.material_batches AS b ON b.batch_id = r.batch_id;

-- one row per steel-bar batch: surface defects by supplier
CREATE OR REPLACE VIEW mart.batches AS
SELECT
    q.batch_id, q.supplier_id, sp.supplier_name, sp.country, q.received_date, q.parts,
    ROUND(q.surface_scrap_ppm, 0)            AS surface_scrap_ppm,
    ROUND(q.vs_line_average, 2)              AS vs_line_average
FROM analysis.batch_quality AS q
JOIN core.suppliers AS sp USING (supplier_id);

-- one row per SPC subgroup on the grinders, in micrometres from nominal
CREATE OR REPLACE VIEW mart.spc AS
SELECT
    machine_id, product_id, subgroup_id, subgroup_ts,
    CAST(subgroup_ts - INTERVAL 6 HOUR AS DATE)          AS shift_date,
    ROUND(xbar_mm * 1000, 2)                             AS xbar_um,
    ROUND(range_mm * 1000, 2)                            AS range_um,
    ROUND(centre_mm * 1000, 2)                           AS centre_um,
    ROUND(ucl_mm * 1000, 2)                              AS ucl_um,
    ROUND(lcl_mm * 1000, 2)                              AS lcl_um,
    ROUND(ucl_range_mm * 1000, 2)                        AS ucl_range_um,
    ROUND(half_tolerance_mm * 1000, 1)                   AS usl_um,
    ROUND(-half_tolerance_mm * 1000, 1)                  AS lsl_um,
    ROUND(z, 2)                                          AS z,
    CASE WHEN rule1 THEN 'Beyond 3 sigma'
         WHEN out_of_control THEN 'Other rule'
         ELSE 'In control' END                           AS signal,
    rule1, rule2, rule3, rule4, range_rule,
    CASE WHEN is_phase2 THEN 'Monitoring' ELSE 'Reference (Jan)' END AS phase
FROM analysis.spc_signals;
