-- Stage 2. The OEE time model: one row per production run (machine x shift).
-- Every OEE number in this project is built from these additive minutes, so any level
-- (machine, line, shift, week, plant) is just SUM(...) / SUM(...) - never an average of ratios.
--
--   planned time        480 - 30 break - planned maintenance
--   - availability loss  breakdowns, setups, minor stops, stops without a reason
--   = run time
--   - performance loss   running slower than the ideal cycle time
--   = net run time       ideal_cycle_s x total_count
--   - quality loss       time spent making scrap: ideal_cycle_s x scrap
--   = fully productive time                         OEE = fully productive / planned

CREATE SCHEMA IF NOT EXISTS analysis;

CREATE OR REPLACE VIEW analysis.run_time_model AS
WITH stops AS (
    SELECT
        e.run_id,
        SUM(e.duration_min) FILTER (WHERE r.loss_type = 'Equipment failure')      AS breakdown_min,
        SUM(e.duration_min) FILTER (WHERE r.loss_type = 'Setup and adjustments')  AS setup_min,
        SUM(e.duration_min) FILTER (WHERE r.loss_type = 'Idling and minor stops') AS minor_stop_min,
        SUM(e.duration_min) FILTER (WHERE r.loss_type = 'Unknown')                AS unknown_stop_min,
        COUNT(*) FILTER (WHERE e.reason_code IN ('CHANGEOVER', 'STARTUP')) > 0    AS starts_with_setup
    FROM core.downtime_events AS e
    JOIN core.downtime_reasons AS r USING (reason_code)
    WHERE NOT r.is_planned
    GROUP BY e.run_id
),
runs AS (
    SELECT
        p.run_id, p.machine_id, m.line_id, m.machine_type, p.product_id, p.batch_id,
        p.shift_date, p.shift_code,
        DATE_TRUNC('week', p.shift_date)::DATE                       AS week_start,
        DATE_TRUNC('month', p.shift_date)::DATE                      AS month_start,
        DAYNAME(p.shift_date)                                        AS weekday,
        p.planned_minutes,
        COALESCE(s.breakdown_min, 0)                                 AS breakdown_min,
        COALESCE(s.setup_min, 0)                                     AS setup_min,
        COALESCE(s.minor_stop_min, 0)                                AS minor_stop_min,
        COALESCE(s.unknown_stop_min, 0)                              AS unknown_stop_min,
        COALESCE(s.starts_with_setup, FALSE)                         AS starts_with_setup,
        ro.ideal_cycle_s,
        p.total_count,
        p.good_count,
        p.total_count - p.good_count                                 AS scrap_count
    FROM core.production_runs AS p
    JOIN core.machines AS m USING (machine_id)
    JOIN core.routings AS ro ON ro.product_id = p.product_id AND ro.machine_type = m.machine_type
    LEFT JOIN stops AS s USING (run_id)
),
scaled AS (
    -- stops are recorded over the whole 480-min shift, planned time is 450 min: when the stops
    -- of a run add up to more than its planned time, they are scaled down so losses never
    -- exceed planned time (a machine broken for the whole shift loses its planned time, no more)
    SELECT
        *,
        breakdown_min + setup_min + minor_stop_min + unknown_stop_min AS unplanned_stop_min,
        CASE WHEN breakdown_min + setup_min + minor_stop_min + unknown_stop_min > planned_minutes
             THEN planned_minutes / (breakdown_min + setup_min + minor_stop_min + unknown_stop_min)
             ELSE 1 END                                               AS stop_scale
    FROM runs
)
SELECT
    run_id, machine_id, line_id, machine_type, product_id, batch_id,
    shift_date, shift_code, week_start, month_start, weekday, starts_with_setup,
    total_count, good_count, scrap_count, ideal_cycle_s,
    planned_minutes                                                   AS planned_min,
    breakdown_min * stop_scale                                        AS breakdown_loss_min,
    setup_min * stop_scale                                            AS setup_loss_min,
    minor_stop_min * stop_scale                                       AS minor_stop_loss_min,
    unknown_stop_min * stop_scale                                     AS unknown_stop_loss_min,
    planned_minutes - unplanned_stop_min * stop_scale                 AS run_min,
    ideal_cycle_s * total_count / 60.0                                AS net_run_min,
    ideal_cycle_s * good_count / 60.0                                 AS fully_productive_min,
    planned_minutes - unplanned_stop_min * stop_scale
        - ideal_cycle_s * total_count / 60.0                          AS speed_loss_min,
    ideal_cycle_s * scrap_count / 60.0                                AS quality_loss_min
FROM scaled;
