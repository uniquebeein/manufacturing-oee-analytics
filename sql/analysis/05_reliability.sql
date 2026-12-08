-- Reliability: MTBF (mean time between failures) and MTTR (mean time to repair) per machine.
-- A long breakdown is cut at shift boundaries in the MES, so first glue the pieces back into
-- one failure (gaps and islands): a new failure starts when a breakdown does not begin
-- exactly where the previous breakdown piece of that machine ended.

CREATE OR REPLACE VIEW analysis.failures AS
WITH pieces AS (
    SELECT
        machine_id, run_id, start_ts, end_ts, reason_code, duration_min,
        CASE WHEN start_ts = LAG(end_ts) OVER (PARTITION BY machine_id ORDER BY start_ts)
             THEN 0 ELSE 1 END                                         AS is_new_failure
    FROM core.downtime_events
    WHERE reason_code IN ('BRK_MECH', 'BRK_ELEC')
),
numbered AS (
    SELECT *, SUM(is_new_failure) OVER (PARTITION BY machine_id ORDER BY start_ts) AS failure_no
    FROM pieces
)
SELECT
    machine_id,
    failure_no,
    ARG_MIN(reason_code, start_ts)          AS reason_code,
    MIN(start_ts)                           AS failure_start,
    MAX(end_ts)                             AS failure_end,
    SUM(duration_min)                       AS repair_min,
    COUNT(*)                                AS shift_pieces
FROM numbered
GROUP BY machine_id, failure_no;

CREATE OR REPLACE VIEW analysis.reliability_by_machine AS
WITH f AS (
    SELECT machine_id, COUNT(*) AS failures, SUM(repair_min) AS repair_min, MAX(repair_min) AS longest_repair_min
    FROM analysis.failures
    GROUP BY machine_id
),
op AS (
    SELECT machine_id, line_id, SUM(run_min) AS operating_min
    FROM analysis.run_time_model
    GROUP BY machine_id, line_id
)
SELECT
    op.machine_id,
    op.line_id,
    COALESCE(f.failures, 0)                                   AS failures,
    op.operating_min / 60                                     AS operating_hours,
    op.operating_min / 60 / NULLIF(f.failures, 0)             AS mtbf_hours,
    f.repair_min / NULLIF(f.failures, 0)                      AS mttr_min,
    f.longest_repair_min,
    -- share of time the machine is available, looking at breakdowns only
    (op.operating_min / NULLIF(f.failures, 0))
        / (op.operating_min / NULLIF(f.failures, 0) + f.repair_min / NULLIF(f.failures, 0)) AS inherent_availability
FROM op
LEFT JOIN f USING (machine_id);
