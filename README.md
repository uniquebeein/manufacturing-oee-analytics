# Manufacturing OEE & Quality Analytics

SQL-first analytics project on a fictional precision-components plant: how well the lines run
(**OEE**), where production time is lost (**downtime Pareto, six big losses, MTBF / MTTR**) and
whether quality stays under control (**scrap, first-pass yield, SPC control charts**).

**Stack:** SQL (DuckDB) · Python (pandas, NumPy) · Tableau Public

> [!NOTE]
> Work in progress — stages 1 and 2 of 3 are done. The data is synthetic (real plant data is
> confidential), generated to follow standard manufacturing logic.

## Roadmap

| Stage | Content | Status |
|------:|---------|:------:|
| 1 | Data generation, SQL schema, data-quality checks in SQL | ✅ done |
| 2 | SQL analysis: OEE, losses, Pareto, MTBF / MTTR, scrap, SPC | ✅ done |
| 3 | Tableau Public dashboards: OEE overview · Downtime & losses · Quality & SPC | planned |

Details: [project plan](docs/project_plan.md) · [data dictionary](docs/data_dictionary.md) ·
[KPI definitions](docs/kpi_definitions.md).

## Key findings

Plant OEE **79.7 %** (availability 91.3 % × performance 88.0 % × quality 99.3 %), Jan – Jun 2026.

1. **The biggest loss is invisible in downtime reports.** Reduced speed costs 3,352 machine-hours
   (11 % of planned time) — more than every kind of stop together. Assembly station **B-AS-02**
   runs at 82 % of its ideal speed: the lowest OEE in the plant (73.7 %) with normal availability.
2. **Three reasons cause 86 % of stop time:** minor stops (53 %), changeovers (18 %),
   mechanical breakdowns (14 %).
3. **Night changeovers on line B take 45 min instead of 25.**
4. **SPC saw the failure coming 9 days early.** The diameter on grinder A-GR-02 was out of
   control from 10 March, at 0.9 % scrap. Without a reaction scrap rose to 20 % and the spindle
   failed on 19 March (19-hour repair).
5. **One supplier, six bad batches:** steel bar from SUP-03 received 9 Feb – 13 Mar had 4.5× the
   normal surface-defect rate.

![SPC chart of grinder A-GR-02](reports/figures/07_spc_xbar_a_gr_02.png)

![Six big losses](reports/figures/03_six_big_losses.png)

Full analysis with all charts, findings and recommendations:
[`notebooks/01_oee_analysis.ipynb`](notebooks/01_oee_analysis.ipynb).

## Stage 2 — SQL analysis

Views in schema `analysis` ([`sql/analysis/`](sql/analysis)), built on the clean `core` tables:

| View | Question | SQL techniques |
|---|---|---|
| `run_time_model` | the OEE time model per run | CTEs, `FILTER`, conditional scaling |
| `oee_by_machine`, `oee_by_shift`, `oee_weekly` | how well did we run? | `GROUPING SETS`, moving average and `LAG` windows |
| `six_big_losses` | where does planned time go? | `CROSS JOIN LATERAL (VALUES …)` unpivot |
| `downtime_pareto` | which stops matter? | running `SUM() OVER`, Pareto class |
| `failures`, `reliability_by_machine` | MTBF / MTTR | gaps and islands: glue breakdowns cut at shift boundaries |
| `scrap_by_defect`, `yield_by_step` | scrap, FPY, rolled throughput yield | `EXP(SUM(LN(x)))` as a product aggregate |
| `supplier_quality`, `batch_quality` | is it the material? | joins to batches and suppliers |
| `spc_subgroups`, `spc_signals`, `spc_daily` | is the process in control? | X̄-R limits, Western Electric rules with window frames |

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
make all     # generate data, build data/plant.duckdb, run the notebook, export Tableau marts
make test    # 37 tests
```

A two-week sample of the export is in [`data/sample/`](data/sample).

## Structure

```text
src/plant/sim/        plant simulation (config, master data, production, injected DQ problems)
src/plant/db.py       builds the DuckDB database, runs the checks, writes the report
src/plant/viz.py      chart style
sql/raw/              load the CSV export
sql/schema.sql        core tables: keys and rules
sql/clean/            cleaning: one file per table
sql/checks/           data-quality checks (raw vs core)
sql/analysis/         OEE, losses, Pareto, MTBF / MTTR, quality, SPC (views)
sql/marts/            flat tables for Tableau, exported to data/marts/*.csv
notebooks/            analysis walkthrough with charts and findings
scripts/              generate_data.py, build_db.py, export_marts.py
docs/                 project plan, data dictionary, KPI definitions
reports/              data-quality report, figures
tests/                generator invariants, checks and cleaning, analysis results
```
