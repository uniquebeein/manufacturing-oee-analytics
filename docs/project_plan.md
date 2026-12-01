# Project plan

**Goal:** show the core toolkit of a manufacturing data analyst — SQL first, Python for data
generation and charts, Tableau for the dashboard — on the questions a plant manager asks every
morning: *How well did we run? Where did we lose time? Is quality under control?*

**Scope:** lighter than a full data-science project. No machine learning; the focus is clean
data, solid SQL and clear business conclusions.

## The plant (fictional)

A plant producing precision automotive components, 3 lines, 3 shifts, 6 months (Jan – Jun 2026).
The data is generated in Python — real plant data is confidential — but follows standard
manufacturing logic: ideal cycle times, changeovers, breakdowns, minor stops, scrap, and
measurements of a critical dimension against specification limits.

| Line | Process | Machines |
|---|---|---|
| A | machining (turning → grinding → washing) | 4 |
| B | assembly | 4 |
| C | end-of-line testing | 3 |

Shifts: morning 06–14, afternoon 14–22, night 22–06.

## Data model (planned)

| Table | Grain | Content |
|---|---|---|
| `dim_line`, `dim_machine` | line / machine | process, machine type, install year |
| `dim_product` | part number | ideal cycle time, nominal size, specification limits |
| `dim_shift`, `dim_date` | shift / day | shift times, calendar, holidays |
| `dim_downtime_reason` | reason code | category (breakdown, changeover, minor stop, material shortage, quality, planned maintenance), planned flag |
| `dim_defect_type`, `dim_supplier` | defect / supplier | defect families, material suppliers |
| `fact_production_run` | machine × shift × product | planned time, run time, total count, good count |
| `fact_downtime_event` | one stop | machine, start, end, reason |
| `fact_scrap` | run × defect | scrapped quantity, material batch |
| `fact_measurement` | one measured part | critical dimension, subgroup of 5 for SPC |

## Patterns hidden in the data (to be discovered in the analysis)

* a grinder whose tool wears out: the measured dimension drifts **before** it breaks down;
* long changeovers on one line on the night shift;
* one supplier's material batches with a higher scrap rate;
* a week of material-shortage stops (a logistics problem, not a production one);
* start-up losses on Monday mornings;
* a machine that runs, but slower than its ideal cycle (performance loss, invisible in downtime).

## Data-quality issues injected on purpose

Duplicate downtime events, overlapping stops on the same machine, negative durations,
missing reason codes, good count higher than total count, inconsistent machine codes.

## Stages

### Stage 1 — data generation & database
* Python generator for the plant (reproducible with a seed).
* SQL schema (DDL) with primary and foreign keys; load into the database.
* Data-quality checks written **in SQL**; cleaning views.
* Deliverables: generator, `sql/schema.sql`, `sql/checks/`, data dictionary, DQ report.

### Stage 2 — SQL analysis
* **OEE** = availability × performance × quality, by plant, line, machine, shift and week.
* **Six big losses**: where planned time turns into lost time.
* **Downtime Pareto** with cumulative share (window functions).
* **MTBF / MTTR** per machine.
* **Scrap rate & first-pass yield** by defect, line and supplier.
* **SPC**: X̄-R control limits and detection of out-of-control signals (Western Electric
  rules) with window functions — shows the tool wear before the breakdown.
* A notebook that runs the SQL, plots results and states findings and recommendations.
* Deliverables: `sql/analysis/*.sql`, notebook, figures, KPI definitions.

### Stage 3 — Tableau dashboard & publishing
* SQL marts exported to CSV (Tableau Public reads files, not databases).
* Three dashboards: **Plant OEE overview** · **Downtime & losses** · **Quality & SPC**.
* Published on Tableau Public; README in the same style as the baggage-flow project.

After each stage: stop, review, explain.

## Tech

* **SQL:** DuckDB — file-based, no server, PostgreSQL-compatible SQL dialect
  (CTEs, window functions, `FILTER`, `QUALIFY`).
* **Python:** pandas, NumPy, duckdb, matplotlib; Jupyter notebook; pytest.
* **Tableau:** Tableau Public (Desktop Public Edition).

## Planned structure

```text
src/plant_sim/        data generator
sql/schema.sql        tables, keys
sql/checks/           data-quality checks
sql/analysis/         OEE, losses, Pareto, MTBF/MTTR, scrap, SPC
sql/marts/            tables for Tableau
notebooks/            analysis walkthrough
data/                 generated data (not versioned) + small sample
tableau/              workbook
docs/                 plan, data dictionary, KPI definitions
tests/                generator invariants, checks pass on clean data
```
