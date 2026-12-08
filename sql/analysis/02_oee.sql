-- OEE = availability x performance x quality, at every level the plant manager asks about.
-- Ratios are built from summed minutes, so A x P x Q = OEE holds exactly at every level.

-- plant -> line -> machine in one query (GROUPING SETS)
CREATE OR REPLACE VIEW analysis.oee_by_machine AS
SELECT
    CASE WHEN GROUPING(line_id) = 1 THEN 'plant'
         WHEN GROUPING(machine_id) = 1 THEN 'line'
         ELSE 'machine' END                                          AS level,
    COALESCE(line_id, 'ALL')                                         AS line_id,
    COALESCE(machine_id, 'ALL')                                      AS machine_id,
    COUNT(*)                                                         AS runs,
    ROUND(SUM(planned_min) / 60, 1)                                  AS planned_hours,
    SUM(run_min) / SUM(planned_min)                                  AS availability,
    SUM(net_run_min) / SUM(run_min)                                  AS performance,
    SUM(fully_productive_min) / SUM(net_run_min)                     AS quality,
    SUM(fully_productive_min) / SUM(planned_min)                     AS oee,
    SUM(total_count)                                                 AS total_count,
    SUM(good_count)                                                  AS good_count
FROM analysis.run_time_model
GROUP BY GROUPING SETS ((), (line_id), (line_id, machine_id));

-- line x shift: does one shift run worse?
CREATE OR REPLACE VIEW analysis.oee_by_shift AS
SELECT
    line_id,
    shift_code,
    SUM(run_min) / SUM(planned_min)                                  AS availability,
    SUM(net_run_min) / SUM(run_min)                                  AS performance,
    SUM(fully_productive_min) / SUM(net_run_min)                     AS quality,
    SUM(fully_productive_min) / SUM(planned_min)                     AS oee
FROM analysis.run_time_model
GROUP BY line_id, shift_code;

-- weekly trend per line, with a 4-week moving average and change vs the previous week
CREATE OR REPLACE VIEW analysis.oee_weekly AS
WITH w AS (
    SELECT
        line_id,
        week_start,
        SUM(run_min) / SUM(planned_min)                              AS availability,
        SUM(net_run_min) / SUM(run_min)                              AS performance,
        SUM(fully_productive_min) / SUM(net_run_min)                 AS quality,
        SUM(fully_productive_min) / SUM(planned_min)                 AS oee
    FROM analysis.run_time_model
    GROUP BY line_id, week_start
)
SELECT
    *,
    AVG(oee) OVER (PARTITION BY line_id ORDER BY week_start ROWS BETWEEN 3 PRECEDING AND CURRENT ROW) AS oee_4wk_avg,
    oee - LAG(oee) OVER (PARTITION BY line_id ORDER BY week_start)                                    AS oee_vs_prev_week
FROM w;
