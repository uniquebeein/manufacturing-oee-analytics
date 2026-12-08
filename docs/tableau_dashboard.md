# Tableau dashboard — how it was built

Three dashboards in Tableau Public (Desktop Public Edition), fixed size 1200 × 800, published at
**[Tableau Public](https://public.tableau.com/app/profile/maksym.pyrizhkov/viz/plant_oee_dashboard/OEEoverview)**.
Workbook: [`tableau/plant_oee_dashboard.twb`](../tableau/plant_oee_dashboard.twb).

## 1. Data sources

Tableau Public reads files, not databases, so the SQL views in schema `mart`
([`sql/marts/marts.sql`](../sql/marts/marts.sql)) are exported to CSV by `make marts`.
All the logic (time model, losses, Pareto, MTBF, SPC limits and rules) stays in SQL; Tableau only
aggregates and draws.

| File | Grain | Rows | Used on |
|---|---|---:|---|
| `runs.csv` | machine × shift | 4,092 | OEE KPIs, OEE by machine / week / shift, quality KPIs, diameter scrap |
| `losses.csv` | run × loss of the six big losses | 28,644 | Six big losses |
| `stops.csv` | one unplanned stop | 26,923 | Downtime Pareto, weekly stops, changeovers |
| `reliability.csv` | machine | 11 | MTBF / MTTR scatter |
| `scrap.csv` | run × defect | 4,174 | Scrap by defect |
| `batches.csv` | material batch | 42 | Supplier batches |
| `spc.csv` | SPC subgroup (5 parts) | 2,228 | X̄ control chart |

Each file is its own data source. Filters (line, month, grinder) work across sources through
**Apply to → All Using Related Data Sources**, because the field names are the same
(`line_id`, `month_start`, `machine_id`).

## 2. Calculated fields

Ratios are computed as **sum over sum**, never as an average of per-row ratios, so every KPI is
weighted by time or parts and matches the SQL results exactly.

| Name | Formula | Check value |
|---|---|---:|
| `OEE` | `SUM([fully_productive_min]) / SUM([planned_min])` | 79.7 % |
| `Availability` | `SUM([run_min]) / SUM([planned_min])` | 91.3 % |
| `Performance` | `SUM([net_run_min]) / SUM([run_min])` | 88.0 % |
| `Quality` | `SUM([fully_productive_min]) / SUM([net_run_min])` | 99.3 % |
| `Hours` | `SUM([minutes]) / 60` | 3,352 h reduced speed |
| `% of planned` | `SUM([minutes]) / TOTAL(SUM([minutes]))` | 11.0 % reduced speed |
| `Stop Hours` | `SUM([duration_min]) / 60` | |
| `Cumulative %` | `RUNNING_SUM(SUM([duration_min])) / TOTAL(SUM([duration_min]))` | 53 / 71 / 86 % |
| `Pareto class` | `"Top 80%"` while the cumulative share *before* the reason is below 80 %, else `"Rest"` | |
| `Parts produced` | `SUM([total_count])` | 3.11M |
| `First-pass yield` | `SUM([good_count]) / SUM([total_count])` | 99.49 % |
| `Scrap ppm` | `SUM([scrap_count]) / SUM([total_count]) * 1000000` | 5,119 |
| `Diameter scrap %` | `SUM([diameter_scrap]) / SUM([total_count])` | 20 % on A-GR-02, 18 Mar |

First-pass yield (counts parts) is higher than OEE quality (weights parts by ideal cycle time) —
see [KPI definitions](kpi_definitions.md).

## 3. Dashboards

### OEE overview — *How well did we run?*
| Sheet | Marks | Notes |
|---|---|---|
| 4 KPI cards | Text | OEE, availability, performance, quality |
| OEE by machine | Bar, colour = line | sorted descending, reference line = plant OEE |
| Weekly OEE | Line, colour = line | annotations: A-GR-02 spindle failure, material shortage |
| OEE by shift | Highlight table | line × shift |

### Downtime & losses — *Where did we lose time?*
| Sheet | Marks | Notes |
|---|---|---|
| Six big losses | Bar | sorted by loss step (Minimum), reduced speed highlighted |
| Downtime Pareto | Bar + cumulative % label | grey after the 80 % line |
| Changeovers | Highlight table | average changeover minutes, line × shift |
| Weekly stops | Stacked bar, colour = stop category | |
| Reliability | Scatter MTBF × MTTR | average reference lines make four quadrants |

### Quality & SPC — *Is quality under control?*
| Sheet | Marks | Notes |
|---|---|---|
| 3 KPI cards | Text | parts produced, first-pass yield, scrap ppm |
| Scrap by defect | Bar, colour = line | |
| Supplier batches | Circle, colour = supplier | median reference line, annotation for the SUP-03 batches |
| SPC X-bar | Circle, red = rule 1 (beyond 3σ) | UCL / centre / LCL from the data, USL / LSL ±10 µm |
| Diameter scrap | Bar | same fixed date axis as the X̄ chart, so the scrap sits under the signals |

The **Grinder** filter (single value) drives the X̄ chart and the diameter scrap strip together.

## 4. Style

* Line colours as in the notebook: A `#2a78d6`, B `#eb6834`, C `#1baf7a`; red `#e34948` only for
  SPC signals; grey for the long tail of the Pareto.
* Workbook locale English (US); fixed dashboard size 1200 × 800.
* Worksheets are hidden on Tableau Public, only the three dashboards are shown as tabs.
