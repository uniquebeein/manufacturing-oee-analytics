-- Downtime events, fixed step by step:
--   1. machine id typed by hand  -> trim, upper case, '_' -> '-'
--   2. start and end swapped      -> LEAST / GREATEST
--   3. no reason entered          -> UNKNOWN (kept visible as its own loss, never guessed)
--   4. the same stop sent twice   -> keep the first event_id
--   5. stop closed too late       -> cut it at the start of the next stop on that machine
-- Then each stop gets the run (machine + shift) it belongs to. The night shift (22:00-06:00)
-- belongs to the day it started on.
INSERT INTO core.downtime_events
WITH normalized AS (
    SELECT
        event_id,
        REPLACE(UPPER(TRIM(machine_id)), '_', '-')   AS machine_id,
        LEAST(start_ts, end_ts)                      AS start_ts,
        GREATEST(start_ts, end_ts)                   AS end_ts,
        COALESCE(reason_code, 'UNKNOWN')             AS reason_code,
        reason_code IS NULL                          AS reason_missing
    FROM raw.downtime_events
),
deduplicated AS (
    SELECT *
    FROM normalized
    QUALIFY ROW_NUMBER() OVER (
        PARTITION BY machine_id, start_ts, end_ts, reason_code ORDER BY event_id) = 1
),
no_overlaps AS (
    SELECT
        * EXCLUDE (end_ts),
        LEAST(end_ts, COALESCE(LEAD(start_ts) OVER w, end_ts)) AS end_ts
    FROM deduplicated
    WINDOW w AS (PARTITION BY machine_id ORDER BY start_ts, event_id)
),
with_shift AS (
    SELECT
        *,
        CASE WHEN HOUR(start_ts) >= 6 AND HOUR(start_ts) < 14 THEN 'M'
             WHEN HOUR(start_ts) >= 14 AND HOUR(start_ts) < 22 THEN 'A'
             ELSE 'N' END                                                   AS shift_code,
        CAST(start_ts - INTERVAL 6 HOUR AS DATE)                            AS shift_date
    FROM no_overlaps
)
SELECT
    event_id,
    machine_id || '_' || STRFTIME(shift_date, '%Y%m%d') || '_' || shift_code AS run_id,
    machine_id,
    start_ts,
    end_ts,
    reason_code,
    ROUND(DATE_DIFF('second', start_ts, end_ts) / 60.0, 2)                   AS duration_min,
    reason_missing
FROM with_shift;
