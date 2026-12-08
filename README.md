# Manufacturing OEE & Quality Analytics

SQL-first analytics project on a fictional precision-components plant: how well the lines run
(**OEE**), where production time is lost (**downtime Pareto, six big losses, MTBF / MTTR**) and
whether quality stays under control (**scrap, first-pass yield, SPC control charts**).

**Stack:** SQL (DuckDB) · Python (pandas, NumPy) · Tableau Public

> [!NOTE]
> Work in progress — stage 1 of 3 is done. The data is synthetic (real plant data is
> confidential), generated to follow standard manufacturing logic.

## Roadmap

| Stage | Content | Status |
|------:|---------|:------:|
| 1 | Data generation, SQL schema, data-quality checks in SQL | ✅ done |
| 2 | SQL analysis: OEE, losses, Pareto, MTBF / MTTR, scrap, SPC | planned |
| 3 | Tableau Public dashboards: OEE overview · Downtime & losses · Quality & SPC | planned |

Details: [project plan](docs/project_plan.md) · [data dictionary](docs/data_dictionary.md).

## Stage 1 — the data and the database

**The plant.** 3 lines (machining → assembly → end-of-line test), 11 machines, 3 shifts,
Jan – Jun 2026: 4,092 production runs (machine × shift), ~27,000 downtime events, ~4,100 scrap
records and ~11,000 SPC measurements of a critical diameter. The generator
([`src/plant/sim/`](src/plant/sim)) works shift by shift like a real MES: product changeovers,
breakdowns, minor stops, tool wear, scrap by defect, material batches by supplier.

**The database.** DuckDB, in three layers:

```text
data/raw/*.csv ──► raw   (export as is, explicit types)       sql/raw/load_raw.sql
                   core  (keys, foreign keys, CHECK rules)    sql/schema.sql
                         ◄── cleaned with SQL                 sql/clean/*.sql
                   meta  (data-quality results)               sql/checks/checks.sql
```

**Data quality.** The export contains the problems real MES data has — duplicate stops,
overlapping stops, start/end swapped, missing reason codes, hand-typed machine ids, PLC
counter resets, a gauge set to micrometres. 24 checks written in SQL run on `raw` and on `core`:

| Result | Checks |
|---|---:|
| OK — no problem in the export | 15 |
| FIXED — found in `raw`, repaired in `core` | 9 |
| FLAGGED — still failing in `core` | 0 |

Full report: [`reports/data_quality_report.md`](reports/data_quality_report.md). The tests prove
the checks find **exactly** the injected rows and the cleaning repairs them.

## Run it

```bash
make setup   # virtualenv + dependencies
make all     # generate data/raw, build data/plant.duckdb, write the DQ report
make test    # 21 tests
```

A two-week sample of the export is in [`data/sample/`](data/sample).

## Structure

```text
src/plant/sim/        plant simulation (config, master data, production, injected DQ problems)
src/plant/db.py       builds the DuckDB database, runs the checks, writes the report
sql/raw/              load the CSV export
sql/schema.sql        core tables: keys and rules
sql/clean/            cleaning: one file per table
sql/checks/           data-quality checks (raw vs core)
scripts/              generate_data.py, build_db.py
docs/                 project plan, data dictionary
reports/              data-quality report
tests/                generator invariants, checks and cleaning
```
