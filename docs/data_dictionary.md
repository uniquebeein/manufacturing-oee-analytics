# Data dictionary

The database `data/plant.duckdb` has three schemas:

| Schema | Content |
|---|---|
| `raw` | the MES / ERP export loaded **as is**: CSV files from `data/raw/`, explicit types, no fixes |
| `core` | the same tables **cleaned**, with primary keys, foreign keys, `NOT NULL` and `CHECK` rules |
| `meta` | `dq_results`: the data-quality checks, run on `raw` and on `core` |
| `analysis` | views for OEE, losses, reliability, quality and SPC — see [KPI definitions](kpi_definitions.md) |

Table names are the same in `raw` and `core`, so every data-quality check runs unchanged on both.
Columns that exist in `core` only are marked **core**.

## Master data

### `lines`
| Column | Type | Description |
|---|---|---|
| `line_id` | VARCHAR, PK | `A`, `B`, `C` |
| `line_name` | VARCHAR | Line A - Machining, Line B - Assembly, Line C - Testing |
| `process` | VARCHAR | what the line does |

### `machines`
| Column | Type | Description |
|---|---|---|
| `machine_id` | VARCHAR, PK | `<line>-<type>-<nn>`, e.g. `A-GR-02` |
| `line_id` | VARCHAR, FK → lines | |
| `machine_type` | VARCHAR | TURNING, GRINDING, ASSEMBLY, PRESS, LASER, TEST, PACKING |
| `description` | VARCHAR | |
| `install_year` | INTEGER | |

### `products`
| Column | Type | Description |
|---|---|---|
| `product_id` | VARCHAR, PK | `VB-100/200/300` valve bodies (line A), `AS-100/200/300` assemblies (lines B, C) |
| `family` | VARCHAR | VALVE_BODY, ASSEMBLY |
| `line_id` | VARCHAR, FK → lines | line where the product is made |
| `nominal_mm`, `lsl_mm`, `usl_mm` | DECIMAL(8,4) | critical diameter: nominal and lower / upper specification limit (±0.01 mm); valve bodies only |

### `routings`
| Column | Type | Description |
|---|---|---|
| `product_id` | VARCHAR, FK → products | PK together with `machine_type` |
| `machine_type` | VARCHAR | |
| `ideal_cycle_s` | DOUBLE | ideal (design) time per part in seconds — the basis of **performance** |

### `shifts`
| Column | Type | Description |
|---|---|---|
| `shift_code` | VARCHAR, PK | `M` 06–14, `A` 14–22, `N` 22–06 |
| `shift_name`, `start_time`, `end_time` | | |
| `planned_break_min` | INTEGER | 30 min per shift, not part of planned production time |

### `downtime_reasons`
| Column | Type | Description |
|---|---|---|
| `reason_code` | VARCHAR, PK | BRK_MECH, BRK_ELEC, CHANGEOVER, STARTUP, TOOL_CHANGE, QUAL_CHECK, MINOR_STOP, MAT_SHORT, UNKNOWN, PM |
| `category` | VARCHAR | Breakdown, Setup, Quality, Minor stop, External, Unknown, Planned |
| `loss_type` | VARCHAR | OEE loss: Equipment failure · Setup and adjustments · Idling and minor stops · Unknown · Planned stop |
| `is_planned` | BOOLEAN | planned stops (PM) are removed from planned production time, not counted as loss |

### `defect_types`
| Column | Type | Description |
|---|---|---|
| `defect_code` | VARCHAR, PK | DIM_OOT (diameter out of tolerance), SURFACE, BURR, ASSEMBLY_FAIL, MARKING, LEAK_FAIL |
| `line_id` | VARCHAR, FK → lines | line where the defect is found |

### `suppliers`
| Column | Type | Description |
|---|---|---|
| `supplier_id` | VARCHAR, PK | SUP-01 … SUP-05 |
| `supplier_name`, `country`, `material` | VARCHAR | steel bar (line A) or components kit (line B) |

### `calendar`
| Column | Type | Description |
|---|---|---|
| `date` | DATE, PK | 2026-01-01 … 2026-06-30 |
| `is_working_day` | BOOLEAN | Mon–Fri except Czech public holidays |
| `holiday_name` | VARCHAR | |

### `material_batches`
| Column | Type | Description |
|---|---|---|
| `batch_id` | VARCHAR, PK | |
| `supplier_id` | VARCHAR, FK → suppliers | |
| `material` | VARCHAR | |
| `received_date` | DATE | goods receipt |
| `quantity_kg` | DOUBLE | |

## Facts

### `production_runs` — one machine in one shift
| Column | Type | Description |
|---|---|---|
| `run_id` | VARCHAR, PK | `<machine>_<yyyymmdd>_<shift>` |
| `machine_id` | VARCHAR, FK → machines | |
| `shift_date` | DATE, FK → calendar | the night shift belongs to the day it **starts** on |
| `shift_code` | VARCHAR, FK → shifts | |
| `product_id` | VARCHAR, FK → products | |
| `batch_id` | VARCHAR, FK → material_batches | material used; empty on line C |
| `planned_minutes` | DOUBLE | planned production time = 480 − 30 break − planned maintenance |
| `total_count` | INTEGER | parts produced (good + scrap) |
| `good_count` | INTEGER | parts right first time |
| `total_imputed` | BOOLEAN, **core** | `total_count` was missing or reset and was rebuilt as good + scrap |

### `downtime_events` — one stop of one machine
| Column | Type | Description |
|---|---|---|
| `event_id` | VARCHAR, PK | |
| `run_id` | VARCHAR, FK → production_runs, **core** | the run the stop belongs to (stops are cut at shift boundaries) |
| `machine_id` | VARCHAR, FK → machines | |
| `start_ts`, `end_ts` | TIMESTAMP | `end_ts > start_ts` |
| `reason_code` | VARCHAR, FK → downtime_reasons | missing reasons become `UNKNOWN` in core |
| `duration_min` | DOUBLE, **core** | |
| `reason_missing` | BOOLEAN, **core** | operator entered no reason |

### `scrap` — scrapped parts of one run by defect
| Column | Type | Description |
|---|---|---|
| `run_id` | VARCHAR, FK → production_runs | PK together with `defect_code` |
| `defect_code` | VARCHAR, FK → defect_types | |
| `scrap_qty` | INTEGER | > 0 |

### `measurements` — one measured part (SPC)
| Column | Type | Description |
|---|---|---|
| `measurement_id` | BIGINT, PK | |
| `machine_id` | VARCHAR, FK → machines | grinders A-GR-01 and A-GR-02 only |
| `run_id` | VARCHAR, FK → production_runs | |
| `measured_ts` | TIMESTAMP | |
| `subgroup_id` | VARCHAR | 5 consecutive parts, up to 4 subgroups per shift (every 2 hours) |
| `characteristic` | VARCHAR | `DIAMETER` |
| `value_mm` | DOUBLE | measured diameter |
| `unit_fixed` | BOOLEAN, **core** | value was exported in micrometres and converted |

## OEE in this model

```text
planned time  = 480 − 30 (break) − planned maintenance             production_runs.planned_minutes
run time      = planned time − unplanned stops                     downtime_events, is_planned = false
availability  = run time / planned time
performance   = ideal_cycle_s × total_count / run time             routings.ideal_cycle_s
quality       = ideal_cycle_s × good_count / (ideal_cycle_s × total_count)
OEE           = availability × performance × quality
```

Full definitions: [KPI definitions](kpi_definitions.md).
