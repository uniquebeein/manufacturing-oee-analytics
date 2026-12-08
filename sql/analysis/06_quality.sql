-- Quality: scrap by defect, first-pass yield, rolled throughput yield, supplier quality.

-- scrap by line and defect, as share of parts produced on that line (ppm = parts per million)
CREATE OR REPLACE VIEW analysis.scrap_by_defect AS
WITH produced AS (
    SELECT m.line_id, SUM(p.total_count) AS total_count
    FROM core.production_runs AS p
    JOIN core.machines AS m USING (machine_id)
    GROUP BY m.line_id
)
SELECT
    d.line_id,
    s.defect_code,
    d.description,
    SUM(s.scrap_qty)                                                    AS scrap_qty,
    SUM(s.scrap_qty) / ANY_VALUE(pr.total_count) * 1e6                  AS scrap_ppm,
    SUM(s.scrap_qty) / SUM(SUM(s.scrap_qty)) OVER (PARTITION BY d.line_id) AS share_of_line_scrap
FROM core.scrap AS s
JOIN core.defect_types AS d USING (defect_code)
JOIN produced AS pr ON pr.line_id = d.line_id
GROUP BY d.line_id, s.defect_code, d.description;

-- first-pass yield per machine type, and rolled throughput yield along the line:
-- RTY = product of the FPY of every step (computed as EXP(SUM(LN(fpy))) - SQL has no PRODUCT())
CREATE OR REPLACE VIEW analysis.yield_by_step AS
WITH steps AS (
    SELECT
        m.line_id,
        m.machine_type,
        SUM(p.good_count)::DOUBLE / SUM(p.total_count)                  AS fpy,
        SUM(p.total_count)                                              AS total_count,
        SUM(p.total_count - p.good_count)                               AS scrap_count
    FROM core.production_runs AS p
    JOIN core.machines AS m USING (machine_id)
    GROUP BY m.line_id, m.machine_type
)
SELECT
    *,
    EXP(SUM(LN(fpy)) OVER (PARTITION BY line_id))                       AS line_rty,
    EXP(SUM(LN(fpy)) OVER ())                                           AS plant_rty
FROM steps;

-- material quality: surface defects on line A by supplier and month of goods receipt
CREATE OR REPLACE VIEW analysis.supplier_quality AS
SELECT
    b.supplier_id,
    sp.supplier_name,
    sp.country,
    DATE_TRUNC('month', b.received_date)::DATE                          AS received_month,
    COUNT(DISTINCT b.batch_id)                                          AS batches,
    SUM(p.total_count)                                                  AS parts,
    SUM(COALESCE(s.scrap_qty, 0))                                       AS surface_scrap,
    SUM(COALESCE(s.scrap_qty, 0)) / SUM(p.total_count) * 1e6            AS surface_scrap_ppm
FROM core.production_runs AS p
JOIN core.material_batches AS b USING (batch_id)
JOIN core.suppliers AS sp USING (supplier_id)
LEFT JOIN core.scrap AS s ON s.run_id = p.run_id AND s.defect_code = 'SURFACE'
WHERE sp.material = 'Steel bar'
GROUP BY ALL;

-- per batch, to point at the exact batches to block / claim
CREATE OR REPLACE VIEW analysis.batch_quality AS
SELECT
    b.batch_id,
    b.supplier_id,
    b.received_date,
    SUM(p.total_count)                                                  AS parts,
    SUM(COALESCE(s.scrap_qty, 0)) / SUM(p.total_count) * 1e6            AS surface_scrap_ppm,
    SUM(COALESCE(s.scrap_qty, 0)) / SUM(p.total_count)
        / (SELECT SUM(COALESCE(s2.scrap_qty, 0)) / SUM(p2.total_count)
           FROM core.production_runs AS p2
           JOIN core.machines AS m2 USING (machine_id)
           LEFT JOIN core.scrap AS s2 ON s2.run_id = p2.run_id AND s2.defect_code = 'SURFACE'
           WHERE m2.line_id = 'A')                                      AS vs_line_average
FROM core.production_runs AS p
JOIN core.material_batches AS b USING (batch_id)
LEFT JOIN core.scrap AS s ON s.run_id = p.run_id AND s.defect_code = 'SURFACE'
WHERE b.material = 'Steel bar'
GROUP BY b.batch_id, b.supplier_id, b.received_date;
