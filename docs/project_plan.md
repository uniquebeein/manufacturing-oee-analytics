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
| A | machining (turning → grinding) | 4 |
| B | assembly, press-fit, laser marking | 4 |
| C | end-of-line testing | 3 |

Shifts: morning 06–14, afternoon 14–22, night 22–06.

## Data model

Built in stage 1 — full column list in the [data dictionary](data_dictionary.md). The same table
names exist in schema `raw` (export as is) and `core` (cleaned, with keys and rules).

| Table | Grain | Content |
|---|---|---|
| `lines`, `machines` | line / machine | process, machine type, install year |
| `products`, `routings` | part number / part × machine type | specification limits; ideal cycle time |
| `shifts`, `calendar` | shift / day | shift times, working days, holidays |
| `downtime_reasons` | reason code | category, OEE loss type, planned flag |
| `defect_types`, `suppliers`, `material_batches` | defect / supplier / batch | defect families, material suppliers, goods receipt |
| `production_runs` | machine × shift | product, batch, planned minutes, total count, good count |
| `downtime_events` | one stop | machine, start, end, reason |
| `scrap` | run × defect | scrapped quantity |
| `measurements` | one measured part | critical diameter, subgroup of 5 for SPC |

## Patterns hidden in the data (to be discovered in the analysis)

* a grinder whose tool wears out: the measured dimension drifts **before** it breaks down;
* long changeovers on one line on the night shift;
* one supplier's material batches with a higher scrap rate;
* a week of material-shortage stops (a logistics problem, not a production one);
* start-up losses on Monday mornings;
* a machine that runs, but slower than its ideal cycle (performance loss, invisible in downtime).

## Data-quality issues injected on purpose

Duplicate downtime events, overlapping stops on the same machine, start and end swapped
(negative durations), missing reason codes, hand-typed machine ids, PLC counter resets
(good count higher than total count), missing counters, measurements in micrometres.

## Stages

### Stage 1 — data generation & database ✅
* Python generator for the plant (reproducible with a seed).
* SQL schema (DDL) with primary and foreign keys; load into the database.
* Data-quality checks written **in SQL**, run on raw and on clean data; cleaning in SQL.
* Deliverables: generator, `sql/schema.sql`, `sql/checks/`, data dictionary, DQ report.

### Stage 2 — SQL analysis ✅
* **OEE** = availability × performance × quality, by plant, line, machine, shift and week.
* **Six big losses**: where planned time turns into lost time.
* **Downtime Pareto** with cumulative share (window functions).
* **MTBF / MTTR** per machine.
* **Scrap rate & first-pass yield** by defect, line and supplier.
* **SPC**: X̄-R control limits and detection of out-of-control signals (Western Electric
  rules) with window functions — shows the tool wear before the breakdown.
* A notebook that runs the SQL, plots results and states findings and recommendations.
* Deliverables: `sql/analysis/*.sql`, notebook, figures, KPI definitions — findings in the README.

### Stage 3 — Tableau dashboard & publishing ✅
* SQL marts exported to CSV (Tableau Public reads files, not databases).
* Three dashboards: **Plant OEE overview** · **Downtime & losses** · **Quality & SPC**.
* Published on Tableau Public; README in the same style as the baggage-flow project.
* Deliverables: `sql/marts/marts.sql`, `tableau/plant_oee_dashboard.twb`,
  [build guide](tableau_dashboard.md), live dashboard linked from the README.

After each stage: stop, review, explain.

## Tech

* **SQL:** DuckDB — file-based, no server, PostgreSQL-compatible SQL dialect
  (CTEs, window functions, `FILTER`, `QUALIFY`).
* **Python:** pandas, NumPy, duckdb, matplotlib; Jupyter notebook; pytest.
* **Tableau:** Tableau Public (Desktop Public Edition).

## Structure

```text
src/plant/sim/        data generator
src/plant/db.py       database build, checks, report
sql/raw/              load the CSV export
sql/schema.sql        tables, keys
sql/clean/            cleaning
sql/checks/           data-quality checks
sql/analysis/         OEE, losses, Pareto, MTBF/MTTR, scrap, SPC
sql/marts/            tables for Tableau
notebooks/            analysis walkthrough
data/                 generated data (not versioned) + small sample
reports/              data-quality report
tableau/              workbook
docs/                 plan, data dictionary, KPI definitions
tests/                generator invariants, checks pass on clean data
```
