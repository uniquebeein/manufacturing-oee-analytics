<p align="center">
  <a href="https://public.tableau.com/app/profile/maksym.pyrizhkov/viz/plant_oee_dashboard/QualitySPC"><img src="assets/dashboard_quality_spc.png" alt="Quality and SPC dashboard: the diameter on grinder A-GR-02 drifts out of control before the spindle failure" width="100%" /></a>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/-SQL_(DuckDB)-FFF000?logo=duckdb&logoColor=black" alt="SQL (DuckDB)" />
  <img src="https://img.shields.io/badge/-Python_3.10+-3776AB?logo=python&logoColor=white" alt="Python" />
  <img src="https://img.shields.io/badge/-pandas-150458?logo=pandas&logoColor=white" alt="pandas" />
  <img src="https://img.shields.io/badge/-Jupyter-F37626?logo=jupyter&logoColor=white" alt="Jupyter" />
  <img src="https://img.shields.io/badge/-Tableau-E97627?logo=tableau&logoColor=white" alt="Tableau" />
  <img src="https://img.shields.io/badge/-pytest-0A9EDC?logo=pytest&logoColor=white" alt="pytest" />
</p>

<p align="center">
  <img src="https://img.shields.io/badge/stages-3%2F3_done-2ea44f" alt="Stages 3 of 3 done" />
  <img src="https://img.shields.io/badge/tests-37_passing-2ea44f?logo=pytest&logoColor=white" alt="37 tests passing" />
  <img src="https://img.shields.io/badge/plant_OEE-79.7%25-2a78d6" alt="Plant OEE 79.7%" />
  <img src="https://img.shields.io/badge/data-synthetic-8a8984" alt="Synthetic data" />
  <a href="https://public.tableau.com/app/profile/maksym.pyrizhkov/viz/plant_oee_dashboard/OEEoverview"><img src="https://img.shields.io/badge/Tableau_Public-live_dashboard-E97627?logo=tableau&logoColor=white" alt="Live dashboard on Tableau Public" /></a>
</p>

<p align="center">
  <a href="#key-findings">Key findings</a> ·
  <a href="#dashboard">Dashboard</a> ·
  <a href="#stage-2--sql-analysis">SQL analysis</a> ·
  <a href="#stage-1--the-data-and-the-database">Data &amp; database</a> ·
  <a href="#run-it">Run it</a> ·
  <a href="#structure">Structure</a>
</p>

> [!NOTE]
> **All data is synthetic.** Real plant data is confidential, so the project starts by simulating
> a precision-components plant shift by shift — following standard manufacturing logic, with the
> messy data a real MES export has.

# Manufacturing OEE & Quality Analytics

SQL-first analytics project on a fictional precision-components plant: how well the lines run
(**OEE**), where production time is lost (**downtime Pareto, six big losses, MTBF / MTTR**) and
whether quality stays under control (**scrap, first-pass yield, SPC control charts**).

```text
simulate MES export -> DuckDB raw -> 24 SQL quality checks -> clean core -> SQL analysis -> marts -> Tableau
```

| At a glance | Count | What it is |
|---|---:|---|
| Simulated period | 6 months | Jan – Jun 2026, Czech working calendar |
| Lines / machines | 3 / 11 | machining → assembly → end-of-line test |
| Production runs | 4,092 | one machine in one shift |
| Downtime events | ~27,000 | every stop with start, end and reason |
| Parts produced | 3.11M | good + scrap |
| SPC measurements | ~11,000 | critical diameter, subgroups of 5 |
| Data-quality checks | 24 | written in SQL, run on raw and clean data |
| Tests | 37 | generator invariants, checks find the injected problems, analysis results |

<div align="center">

<table aria-label="Main project links">
<tr>
<td width="33%" align="center">
  <a href="sql/analysis"><strong>🧮 SQL analysis</strong></a><br />
  <sub>OEE, losses, Pareto, MTBF / MTTR, SPC · <a href="docs/kpi_definitions.md">KPI definitions</a></sub>
</td>
<td width="33%" align="center">
  <a href="notebooks/01_oee_analysis.ipynb"><strong>📓 Analysis notebook</strong></a><br />
  <sub>charts, findings, recommendations</sub>
</td>
<td width="33%" align="center">
  <a href="https://public.tableau.com/app/profile/maksym.pyrizhkov/viz/plant_oee_dashboard/OEEoverview"><strong>📊 Live dashboard</strong></a><br />
  <sub>Tableau Public · <a href="docs/tableau_dashboard.md">how it was built</a></sub>
</td>
</tr>
</table>

</div>

## Roadmap

| Stage | Content | Status |
|------:|---------|:------:|
| 1 | Data generation, SQL schema, data-quality checks in SQL | ✅ done |
| 2 | SQL analysis: OEE, losses, Pareto, MTBF / MTTR, scrap, SPC | ✅ done |
| 3 | Tableau Public dashboards: OEE overview · Downtime & losses · Quality & SPC | ✅ done |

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

![Six big losses](reports/figures/03_six_big_losses.png)

Full analysis with all charts, findings and recommendations:
[`notebooks/01_oee_analysis.ipynb`](notebooks/01_oee_analysis.ipynb).

## Dashboard

**▶ [Open the live dashboard on Tableau Public](https://public.tableau.com/app/profile/maksym.pyrizhkov/viz/plant_oee_dashboard/OEEoverview)**

Three dashboards on seven CSV marts exported from DuckDB — all the logic stays in SQL, Tableau
aggregates and draws. Every KPI matches the SQL results.

| Dashboard | Question it answers |
|---|---|
| **OEE overview** | How well did we run — by machine, week and shift? |
| **Downtime & losses** | Where did the time go — six big losses, Pareto of stops, changeovers, MTBF / MTTR? |
| **Quality & SPC** | Is quality under control — scrap by defect, supplier batches, X̄ chart of the critical diameter? |

<table aria-label="Dashboards">
<tr>
<td width="50%" align="center">
  <a href="https://public.tableau.com/app/profile/maksym.pyrizhkov/viz/plant_oee_dashboard/OEEoverview"><img src="assets/dashboard_oee_overview.png" alt="OEE overview dashboard: OEE, availability, performance, quality, OEE by machine, weekly OEE, OEE by shift" width="100%" /></a><br />
  <sub><strong>OEE overview</strong> — KPIs, OEE by machine, weekly trend with events, line × shift</sub>
</td>
<td width="50%" align="center">
  <a href="https://public.tableau.com/app/profile/maksym.pyrizhkov/viz/plant_oee_dashboard/Downtimelosses"><img src="assets/dashboard_downtime_losses.png" alt="Downtime and losses dashboard: six big losses, downtime Pareto, changeovers, weekly stops, MTBF and MTTR" width="100%" /></a><br />
  <sub><strong>Downtime &amp; losses</strong> — six big losses, Pareto, changeovers, MTBF × MTTR</sub>
</td>
</tr>
</table>

The **Quality & SPC** dashboard is the image at the top of this page.

Workbook: [`tableau/plant_oee_dashboard.twb`](tableau/) (data from `make marts`) ·
build guide: [docs/tableau_dashboard.md](docs/tableau_dashboard.md).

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
tableau/              Tableau workbook (3 dashboards)
assets/               dashboard images for this README
notebooks/            analysis walkthrough with charts and findings
scripts/              generate_data.py, build_db.py, export_marts.py
docs/                 project plan, data dictionary, KPI definitions, Tableau build guide
reports/              data-quality report, figures
tests/                generator invariants, checks and cleaning, analysis results
```

<p align="center"><sub>Built as a data analyst portfolio project · SQL · DuckDB · Python · Tableau</sub></p>
