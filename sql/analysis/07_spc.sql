-- SPC: X-bar / R control charts of the critical diameter on the grinders.
-- Values are taken as deviation from the nominal of the product, so all products of a machine
-- share one chart. Control limits come from a stable reference period (January = phase I)
-- and are then used to watch the rest of the half-year (phase II).
--
-- Constants for subgroups of n = 5:  A2 = 0.577, D3 = 0, D4 = 2.114
--   X-bar chart:  centre +- A2 x R-bar          (that is +- 3 sigma of the subgroup mean)
--   R chart:      0 .. D4 x R-bar

CREATE OR REPLACE VIEW analysis.spc_subgroups AS
WITH dev AS (
    SELECT
        ms.machine_id, ms.run_id, ms.subgroup_id, ms.measured_ts, r.product_id,
        ms.value_mm - p.nominal_mm::DOUBLE                              AS dev_mm,
        p.usl_mm::DOUBLE - p.nominal_mm::DOUBLE                         AS half_tolerance_mm
    FROM core.measurements AS ms
    JOIN core.production_runs AS r USING (run_id)
    JOIN core.products AS p USING (product_id)
),
subgroups AS (
    SELECT
        machine_id, run_id, subgroup_id, product_id,
        MIN(measured_ts)                    AS subgroup_ts,
        AVG(dev_mm)                         AS xbar_mm,
        MAX(dev_mm) - MIN(dev_mm)           AS range_mm,
        COUNT(*)                            AS n,
        ANY_VALUE(half_tolerance_mm)        AS half_tolerance_mm
    FROM dev
    GROUP BY machine_id, run_id, subgroup_id, product_id
),
limits AS (
    SELECT machine_id, AVG(xbar_mm) AS centre_mm, AVG(range_mm) AS rbar_mm
    FROM subgroups
    WHERE subgroup_ts < DATE '2026-02-01'
    GROUP BY machine_id
)
SELECT
    s.*,
    l.centre_mm,
    l.rbar_mm,
    l.centre_mm + 0.577 * l.rbar_mm                     AS ucl_mm,
    l.centre_mm - 0.577 * l.rbar_mm                     AS lcl_mm,
    2.114 * l.rbar_mm                                   AS ucl_range_mm,
    0.577 * l.rbar_mm / 3                               AS sigma_xbar_mm,
    (s.xbar_mm - l.centre_mm) / (0.577 * l.rbar_mm / 3) AS z,
    s.subgroup_ts >= DATE '2026-02-01'                  AS is_phase2
FROM subgroups AS s
JOIN limits AS l USING (machine_id);

-- Western Electric rules, evaluated in time order per machine with window frames:
--   rule 1  one point beyond 3 sigma
--   rule 2  2 of the last 3 points beyond 2 sigma on the same side
--   rule 3  4 of the last 5 points beyond 1 sigma on the same side
--   rule 4  8 points in a row on the same side of the centre line
--   range   subgroup range above its upper control limit (spread, not position)
CREATE OR REPLACE VIEW analysis.spc_signals AS
WITH flags AS (
    SELECT
        *,
        ABS(z) > 3                                                                      AS rule1,
        GREATEST(SUM((z > 2)::INT) OVER w3, SUM((z < -2)::INT) OVER w3) >= 2            AS rule2,
        GREATEST(SUM((z > 1)::INT) OVER w5, SUM((z < -1)::INT) OVER w5) >= 4            AS rule3,
        COUNT(*) OVER w8 = 8 AND (MIN(z) OVER w8 > 0 OR MAX(z) OVER w8 < 0)             AS rule4,
        range_mm > ucl_range_mm                                                         AS range_rule
    FROM analysis.spc_subgroups
    WINDOW
        w3 AS (PARTITION BY machine_id ORDER BY subgroup_ts ROWS 2 PRECEDING),
        w5 AS (PARTITION BY machine_id ORDER BY subgroup_ts ROWS 4 PRECEDING),
        w8 AS (PARTITION BY machine_id ORDER BY subgroup_ts ROWS 7 PRECEDING)
)
SELECT
    *,
    rule1 OR rule2 OR rule3 OR rule4 OR range_rule                                      AS out_of_control
FROM flags;

-- daily view per grinder: SPC signals next to the scrap they warn about
CREATE OR REPLACE VIEW analysis.spc_daily AS
WITH sig AS (
    SELECT
        machine_id,
        CAST(subgroup_ts - INTERVAL 6 HOUR AS DATE)     AS day,
        COUNT(*)                                        AS subgroups,
        AVG(xbar_mm)                                    AS avg_xbar_mm,
        MAX(xbar_mm)                                    AS max_xbar_mm,
        COUNT(*) FILTER (WHERE rule1)                   AS rule1_signals,
        COUNT(*) FILTER (WHERE out_of_control)          AS any_signals
    FROM analysis.spc_signals
    GROUP BY ALL
),
scrap AS (
    SELECT r.machine_id, r.shift_date AS day,
           SUM(COALESCE(s.scrap_qty, 0)) / SUM(r.total_count) AS dim_scrap_rate
    FROM core.production_runs AS r
    LEFT JOIN core.scrap AS s ON s.run_id = r.run_id AND s.defect_code = 'DIM_OOT'
    WHERE r.machine_id IN (SELECT DISTINCT machine_id FROM core.measurements)
    GROUP BY ALL
)
SELECT *
FROM scrap
LEFT JOIN sig USING (machine_id, day);
