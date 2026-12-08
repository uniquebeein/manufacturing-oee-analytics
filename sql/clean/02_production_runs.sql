-- Counters: when total_count is missing or smaller than good_count (PLC counter reset),
-- rebuild it from what we know for sure: good parts + scrapped parts of the run.
INSERT INTO core.production_runs
WITH scrap_per_run AS (
    SELECT run_id, SUM(scrap_qty) AS scrap_qty
    FROM raw.scrap
    GROUP BY run_id
)
SELECT
    r.run_id,
    r.machine_id,
    r.shift_date,
    r.shift_code,
    r.product_id,
    r.batch_id,
    r.planned_minutes,
    CASE WHEN r.total_count IS NULL OR r.total_count < r.good_count
         THEN r.good_count + COALESCE(s.scrap_qty, 0)
         ELSE r.total_count END                                       AS total_count,
    r.good_count,
    (r.total_count IS NULL OR r.total_count < r.good_count)           AS total_imputed
FROM raw.production_runs AS r
LEFT JOIN scrap_per_run AS s USING (run_id);
