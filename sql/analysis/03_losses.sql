-- Where planned time is lost: the six big losses of OEE.
-- Stops are recorded by the MES with a reason, so minor stops reduce availability here
-- (in plants without stop recording they hide inside performance).
-- Quality loss is split by whether the run started with a changeover / start-up
-- (start-up rejects) or not (process defects in stable production).

CREATE OR REPLACE VIEW analysis.six_big_losses AS
WITH t AS (
    SELECT
        line_id,
        machine_id,
        SUM(planned_min)                                                AS planned_min,
        SUM(breakdown_loss_min)                                         AS equipment_failure,
        SUM(setup_loss_min)                                             AS setup_and_adjustments,
        SUM(minor_stop_loss_min)                                        AS idling_and_minor_stops,
        SUM(unknown_stop_loss_min)                                      AS stops_without_reason,
        SUM(speed_loss_min)                                             AS reduced_speed,
        SUM(quality_loss_min) FILTER (WHERE starts_with_setup)          AS startup_rejects,
        SUM(quality_loss_min) FILTER (WHERE NOT starts_with_setup)      AS process_defects,
        SUM(fully_productive_min)                                       AS fully_productive
    FROM analysis.run_time_model
    GROUP BY GROUPING SETS ((), (line_id), (line_id, machine_id))
)
SELECT
    COALESCE(t.line_id, 'ALL')                AS line_id,
    COALESCE(t.machine_id, 'ALL')             AS machine_id,
    l.step,
    l.loss_group,
    l.loss,
    COALESCE(l.minutes, 0)                    AS minutes,
    COALESCE(l.minutes, 0) / t.planned_min    AS share_of_planned
FROM t
CROSS JOIN LATERAL (VALUES
    (0, 'Planned time',  'Planned production time',  t.planned_min),
    (1, 'Availability',  'Equipment failure',        t.equipment_failure),
    (2, 'Availability',  'Setup and adjustments',    t.setup_and_adjustments),
    (3, 'Availability',  'Idling and minor stops',   t.idling_and_minor_stops),
    (4, 'Availability',  'Stops without a reason',   t.stops_without_reason),
    (5, 'Performance',   'Reduced speed',            t.reduced_speed),
    (6, 'Quality',       'Start-up rejects',         t.startup_rejects),
    (7, 'Quality',       'Process defects',          t.process_defects),
    (8, 'Result',        'Fully productive time',    t.fully_productive)
) AS l(step, loss_group, loss, minutes);

-- weekly unplanned stop minutes by line and category: shows one-off events (e.g. a shortage)
CREATE OR REPLACE VIEW analysis.weekly_stops AS
SELECT
    m.line_id,
    DATE_TRUNC('week', r.shift_date)::DATE    AS week_start,
    dr.category,
    COUNT(*)                                  AS events,
    SUM(e.duration_min)                       AS stop_min
FROM core.downtime_events AS e
JOIN core.production_runs AS r USING (run_id)
JOIN core.machines AS m ON m.machine_id = e.machine_id
JOIN core.downtime_reasons AS dr USING (reason_code)
WHERE NOT dr.is_planned
GROUP BY ALL;

-- setups: average changeover / start-up length by line, shift and weekday
CREATE OR REPLACE VIEW analysis.setup_times AS
SELECT
    m.line_id,
    r.shift_code,
    DAYNAME(r.shift_date)                     AS weekday,
    e.reason_code,
    COUNT(*)                                  AS events,
    AVG(e.duration_min)                       AS avg_min,
    MEDIAN(e.duration_min)                    AS median_min,
    SUM(e.duration_min)                       AS total_min
FROM core.downtime_events AS e
JOIN core.production_runs AS r USING (run_id)
JOIN core.machines AS m ON m.machine_id = e.machine_id
WHERE e.reason_code IN ('CHANGEOVER', 'STARTUP')
GROUP BY ALL;
