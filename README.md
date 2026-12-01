# Manufacturing OEE & Quality Analytics

SQL-first analytics project on a fictional precision-components plant: how well the lines run
(**OEE**), where production time is lost (**downtime Pareto, six big losses, MTBF / MTTR**) and
whether quality stays under control (**scrap, first-pass yield, SPC control charts**).

**Stack:** SQL (DuckDB) · Python (pandas, NumPy) · Tableau Public

> [!NOTE]
> Work in progress. The data will be synthetic — real plant data is confidential — and
> generated to follow standard manufacturing logic.

## Roadmap

| Stage | Content | Status |
|------:|---------|:------:|
| 1 | Data generation, SQL schema, data-quality checks in SQL | planned |
| 2 | SQL analysis: OEE, losses, Pareto, MTBF / MTTR, scrap, SPC | planned |
| 3 | Tableau Public dashboards: OEE overview · Downtime & losses · Quality & SPC | planned |

Details: [project plan](docs/project_plan.md).
