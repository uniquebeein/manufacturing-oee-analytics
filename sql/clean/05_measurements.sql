-- A diameter of ~12 000 "mm" is a gauge set to micrometres: convert, and flag the row.
INSERT INTO core.measurements
SELECT
    measurement_id,
    machine_id,
    run_id,
    measured_ts,
    subgroup_id,
    characteristic,
    CASE WHEN value_mm > 1000 THEN value_mm / 1000 ELSE value_mm END AS value_mm,
    value_mm > 1000                                                  AS unit_fixed
FROM raw.measurements;
