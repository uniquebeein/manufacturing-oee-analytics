# KPI definitions

How every number in `sql/analysis/` is defined. All ratios are built from **summed** minutes or
counts (never an average of per-run ratios), so they stay correct at any level of aggregation.

## Time model of OEE (`analysis.run_time_model`, one row per run = machine × shift)

| Term | Definition |
|---|---|
| Shift time | 480 min |
| Planned production time | 480 − 30 min break − planned maintenance (`PM`) |
| Unplanned stops | all stops with `is_planned = false`: breakdowns, setups, minor stops, stops without a reason, material shortage |
| Run time | planned time − unplanned stops. Stops are recorded over the whole shift; if they add up to more than planned time, they are scaled down so a run never loses more than its planned time |
| Net run time | ideal cycle time × total count — the time the output would take at ideal speed |
| Fully productive time | ideal cycle time × good count |

## OEE

| KPI | Formula | Meaning |
|---|---|---|
| Availability | run time / planned time | share of planned time the machine was running |
| Performance | net run time / run time | speed while running, vs the ideal cycle time |
| Quality | fully productive time / net run time | good parts, weighted by cycle time |
| **OEE** | fully productive time / planned time = A × P × Q | share of planned time spent making good parts at ideal speed |

Quality is weighted by ideal cycle time so that A × P × Q equals OEE exactly when a machine makes
several products. Weighted by parts it differs by less than 0.1 pt here.

## Six big losses (`analysis.six_big_losses`)

| OEE factor | Loss | Source |
|---|---|---|
| Availability | Equipment failure | `BRK_MECH`, `BRK_ELEC` |
| Availability | Setup and adjustments | `CHANGEOVER`, `STARTUP`, `TOOL_CHANGE`, `QUAL_CHECK` |
| Availability | Idling and minor stops | `MINOR_STOP`, `MAT_SHORT` |
| Availability | Stops without a reason | `UNKNOWN` (no reason entered) |
| Performance | Reduced speed | run time − net run time |
| Quality | Start-up rejects | scrap time in runs that began with a changeover or start-up |
| Quality | Process defects | scrap time in all other runs |

Minor stops are recorded by the MES with a reason, so here they reduce **availability**. In plants
without stop recording, the same loss hides inside performance.

## Downtime

| KPI | Formula |
|---|---|
| Pareto share | stop minutes of a reason / all unplanned stop minutes |
| Cumulative share | running total of the share, reasons sorted by minutes (descending) |
| Pareto class | A = reasons needed to reach 80 % of stop time, B = the rest |

## Reliability (`analysis.failures`, `analysis.reliability_by_machine`)

| KPI | Formula |
|---|---|
| Failure | a breakdown (`BRK_*`). Pieces cut at shift boundaries are glued back together: a piece that starts exactly where the previous breakdown piece ended is the same failure |
| MTBF | operating (run) hours / number of failures |
| MTTR | repair minutes / number of failures |
| Inherent availability | MTBF / (MTBF + MTTR) |

## Quality

| KPI | Formula |
|---|---|
| Scrap rate (ppm) | scrapped parts / parts produced × 1,000,000 |
| First-pass yield (FPY) | good count / total count of one process step |
| Rolled throughput yield (RTY) | product of the FPY of all steps = `EXP(SUM(LN(fpy)))` — chance that a part passes every step first time |

## SPC (`analysis.spc_subgroups`, `analysis.spc_signals`)

* Characteristic: diameter of the valve body on the grinders, as **deviation from the product nominal**,
  so all products of a machine share one chart. Specification: nominal ± 10 µm.
* Subgroup: 5 consecutive parts, up to 4 subgroups per shift.
* Control limits from January (phase I, stable process), applied from February on (phase II).

| Chart | Centre line | Limits (n = 5) |
|---|---|---|
| X̄ (subgroup mean) | X̿ = mean of subgroup means | X̿ ± A₂·R̄, A₂ = 0.577 |
| R (subgroup range) | R̄ = mean range | 0 … D₄·R̄, D₄ = 2.114 |

Western Electric rules (σ = A₂·R̄ / 3, the standard deviation of a subgroup mean):

1. one point beyond 3σ;
2. 2 of 3 consecutive points beyond 2σ on the same side;
3. 4 of 5 consecutive points beyond 1σ on the same side;
4. 8 consecutive points on the same side of the centre line.

Rules 3 and 4 also fire on the normal saw-tooth of tool wear between wheel changes; rule 1 is the
one that separates the abnormal drift in March from normal wear.
