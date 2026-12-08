-- Data-quality checks. Every check runs twice - on schema "raw" and on schema "core" -
-- so the report shows what was wrong in the export and whether the cleaning step fixed it.
--
-- Format: each check starts with a line  "-- check: CODE | table | description"
-- and returns one row: n_checked (rows looked at), n_failed (rows that break the rule).
-- {s} is replaced by the schema name.

-- check: MD01 | machines | machine_id is unique
SELECT COUNT(*) AS n_checked, COUNT(*) - COUNT(DISTINCT machine_id) AS n_failed
FROM {s}.machines;

-- check: MD02 | routings | every product x machine type that ran has an ideal cycle time
SELECT COUNT(*) AS n_checked, COUNT(*) FILTER (WHERE ro.ideal_cycle_s IS NULL) AS n_failed
FROM {s}.production_runs AS r
JOIN {s}.machines AS m USING (machine_id)
LEFT JOIN {s}.routings AS ro ON ro.product_id = r.product_id AND ro.machine_type = m.machine_type;

-- check: BT01 | material_batches | batch supplier exists
SELECT COUNT(*) AS n_checked, COUNT(*) FILTER (WHERE s.supplier_id IS NULL) AS n_failed
FROM {s}.material_batches AS b
LEFT JOIN {s}.suppliers AS s USING (supplier_id);

-- check: PR01 | production_runs | run_id is unique
SELECT COUNT(*) AS n_checked, COUNT(*) - COUNT(DISTINCT run_id) AS n_failed
FROM {s}.production_runs;

-- check: PR02 | production_runs | machine exists
SELECT COUNT(*) AS n_checked, COUNT(*) FILTER (WHERE m.machine_id IS NULL) AS n_failed
FROM {s}.production_runs AS r
LEFT JOIN {s}.machines AS m USING (machine_id);

-- check: PR03 | production_runs | product exists
SELECT COUNT(*) AS n_checked, COUNT(*) FILTER (WHERE p.product_id IS NULL) AS n_failed
FROM {s}.production_runs AS r
LEFT JOIN {s}.products AS p USING (product_id);

-- check: PR04 | production_runs | total_count is filled
SELECT COUNT(*) AS n_checked, COUNT(*) FILTER (WHERE total_count IS NULL) AS n_failed
FROM {s}.production_runs;

-- check: PR05 | production_runs | good_count <= total_count
SELECT COUNT(*) AS n_checked, COUNT(*) FILTER (WHERE good_count > total_count) AS n_failed
FROM {s}.production_runs;

-- check: PR06 | production_runs | total_count = good_count + scrap
SELECT COUNT(*) AS n_checked,
       COUNT(*) FILTER (WHERE r.total_count IS DISTINCT FROM r.good_count + COALESCE(s.scrap_qty, 0)) AS n_failed
FROM {s}.production_runs AS r
LEFT JOIN (SELECT run_id, SUM(scrap_qty) AS scrap_qty FROM {s}.scrap GROUP BY run_id) AS s USING (run_id);

-- check: PR07 | production_runs | planned minutes between 0 and 450 (shift 480 - break 30)
SELECT COUNT(*) AS n_checked, COUNT(*) FILTER (WHERE planned_minutes NOT BETWEEN 0 AND 450) AS n_failed
FROM {s}.production_runs;

-- check: PR08 | production_runs | runs only on working days
SELECT COUNT(*) AS n_checked, COUNT(*) FILTER (WHERE c.is_working_day IS DISTINCT FROM TRUE) AS n_failed
FROM {s}.production_runs AS r
LEFT JOIN {s}.calendar AS c ON c.date = r.shift_date;

-- check: PR09 | production_runs | material batch exists (when the line uses one)
SELECT COUNT(*) FILTER (WHERE r.batch_id IS NOT NULL) AS n_checked,
       COUNT(*) FILTER (WHERE r.batch_id IS NOT NULL AND b.batch_id IS NULL) AS n_failed
FROM {s}.production_runs AS r
LEFT JOIN {s}.material_batches AS b USING (batch_id);

-- check: DT01 | downtime_events | event_id is unique
SELECT COUNT(*) AS n_checked, COUNT(*) - COUNT(DISTINCT event_id) AS n_failed
FROM {s}.downtime_events;

-- check: DT02 | downtime_events | no duplicate stops (same machine, start, end, reason)
SELECT COUNT(*) AS n_checked,
       COUNT(*) - (SELECT COUNT(*) FROM (SELECT DISTINCT machine_id, start_ts, end_ts, reason_code
                                         FROM {s}.downtime_events)) AS n_failed
FROM {s}.downtime_events;

-- check: DT03 | downtime_events | machine exists
SELECT COUNT(*) AS n_checked, COUNT(*) FILTER (WHERE m.machine_id IS NULL) AS n_failed
FROM {s}.downtime_events AS e
LEFT JOIN {s}.machines AS m USING (machine_id);

-- check: DT04 | downtime_events | end is after start
SELECT COUNT(*) AS n_checked, COUNT(*) FILTER (WHERE end_ts <= start_ts) AS n_failed
FROM {s}.downtime_events;

-- check: DT05 | downtime_events | reason code is entered
SELECT COUNT(*) AS n_checked, COUNT(*) FILTER (WHERE reason_code IS NULL) AS n_failed
FROM {s}.downtime_events;

-- check: DT06 | downtime_events | reason code exists in the reason list
SELECT COUNT(*) FILTER (WHERE e.reason_code IS NOT NULL) AS n_checked,
       COUNT(*) FILTER (WHERE e.reason_code IS NOT NULL AND r.reason_code IS NULL) AS n_failed
FROM {s}.downtime_events AS e
LEFT JOIN {s}.downtime_reasons AS r USING (reason_code);

-- check: DT07 | downtime_events | stops of one machine do not overlap
SELECT COUNT(*) AS n_checked, COUNT(*) FILTER (WHERE end_ts > next_start) AS n_failed
FROM (
    SELECT end_ts, LEAD(start_ts) OVER (PARTITION BY machine_id ORDER BY start_ts, event_id) AS next_start
    FROM {s}.downtime_events
);

-- check: DT08 | downtime_events | a stop is not longer than one shift (480 min)
SELECT COUNT(*) AS n_checked,
       COUNT(*) FILTER (WHERE DATE_DIFF('minute', start_ts, end_ts) > 480) AS n_failed
FROM {s}.downtime_events;

-- check: SC01 | scrap | run exists
SELECT COUNT(*) AS n_checked, COUNT(*) FILTER (WHERE r.run_id IS NULL) AS n_failed
FROM {s}.scrap AS s
LEFT JOIN {s}.production_runs AS r USING (run_id);

-- check: SC02 | scrap | defect code exists
SELECT COUNT(*) AS n_checked, COUNT(*) FILTER (WHERE d.defect_code IS NULL) AS n_failed
FROM {s}.scrap AS s
LEFT JOIN {s}.defect_types AS d USING (defect_code);

-- check: MS01 | measurements | diameter within 0.5 mm of nominal (catches wrong units)
SELECT COUNT(*) AS n_checked,
       COUNT(*) FILTER (WHERE p.nominal_mm IS NULL OR ABS(ms.value_mm - p.nominal_mm) > 0.5) AS n_failed
FROM {s}.measurements AS ms
LEFT JOIN {s}.production_runs AS r USING (run_id)
LEFT JOIN {s}.products AS p USING (product_id);

-- check: MS02 | measurements | every SPC subgroup has 5 parts
SELECT COUNT(*) AS n_checked, COUNT(*) FILTER (WHERE n <> 5) AS n_failed
FROM (SELECT subgroup_id, COUNT(*) AS n FROM {s}.measurements GROUP BY subgroup_id);
