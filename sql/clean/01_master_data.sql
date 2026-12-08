-- Master data arrives clean from the ERP: copy it as is (the constraints still verify it).
INSERT INTO core.lines            SELECT * FROM raw.lines;
INSERT INTO core.machines         SELECT * FROM raw.machines;
INSERT INTO core.products         SELECT * FROM raw.products;
INSERT INTO core.routings         SELECT * FROM raw.routings;
INSERT INTO core.shifts           SELECT * FROM raw.shifts;
INSERT INTO core.downtime_reasons SELECT * FROM raw.downtime_reasons;
INSERT INTO core.defect_types     SELECT * FROM raw.defect_types;
INSERT INTO core.suppliers        SELECT * FROM raw.suppliers;
INSERT INTO core.calendar         SELECT * FROM raw.calendar;
INSERT INTO core.material_batches SELECT * FROM raw.material_batches;
