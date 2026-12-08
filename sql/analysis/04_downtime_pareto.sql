-- Pareto of unplanned downtime: which few reasons cause most of the lost time.
-- Cumulative share with a running SUM() window; class A = reasons inside the first 80 %.

CREATE OR REPLACE VIEW analysis.downtime_pareto AS
WITH by_reason AS (
    SELECT
        e.reason_code,
        dr.description,
        dr.category,
        COUNT(*)                     AS events,
        SUM(e.duration_min)          AS stop_min,
        AVG(e.duration_min)          AS avg_stop_min
    FROM core.downtime_events AS e
    JOIN core.downtime_reasons AS dr USING (reason_code)
    WHERE NOT dr.is_planned
    GROUP BY ALL
),
ranked AS (
    SELECT
        *,
        stop_min / SUM(stop_min) OVER ()                                         AS share,
        SUM(stop_min) OVER (ORDER BY stop_min DESC
                            ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW)
            / SUM(stop_min) OVER ()                                              AS cumulative_share,
        ROW_NUMBER() OVER (ORDER BY stop_min DESC)                               AS rank
    FROM by_reason
)
SELECT
    *,
    CASE WHEN cumulative_share - share < 0.80 THEN 'A' ELSE 'B' END              AS pareto_class
FROM ranked;

-- the same per machine: top 3 reasons of every machine
CREATE OR REPLACE VIEW analysis.downtime_top_reasons_by_machine AS
SELECT
    e.machine_id,
    e.reason_code,
    COUNT(*)                                                                     AS events,
    SUM(e.duration_min)                                                          AS stop_min,
    SUM(e.duration_min) / SUM(SUM(e.duration_min)) OVER (PARTITION BY e.machine_id) AS share_of_machine,
    ROW_NUMBER() OVER (PARTITION BY e.machine_id ORDER BY SUM(e.duration_min) DESC) AS rank
FROM core.downtime_events AS e
JOIN core.downtime_reasons AS dr USING (reason_code)
WHERE NOT dr.is_planned
GROUP BY e.machine_id, e.reason_code
QUALIFY rank <= 3;
