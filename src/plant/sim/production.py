"""The plant, shift by shift: what each machine produced, when it stopped and why, what was scrapped.

One production run = one machine in one shift (the grain most MES systems report OEE at).
For each run the simulation decides, in this order:

1. product (each line keeps a product for several shifts, then changes over),
2. stops - fixed ones at the start of the shift (start-up, changeover, tool change, planned
   maintenance) and random ones during it (breakdowns, minor stops, material shortage, quality checks),
3. output - run time x ideal speed x the machine's real speed,
4. scrap - by defect type; on the grinders it follows from the measured diameter vs the spec,
5. SPC measurements - subgroups of 5 parts on the grinders.

Stops are cut at shift boundaries, as an MES does: a long breakdown appears as one event per shift.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from . import reference as ref
from .config import SimulationConfig

SUBGROUP_SIZE = 5
SUBGROUP_OFFSETS_MIN = (60, 180, 300, 420)   # a subgroup every 2 hours of the shift


# ------------------------------------------------------------------------------ calendar
def calendar(cfg: SimulationConfig) -> pd.DataFrame:
    days = cfg.dates
    holiday = [ref.HOLIDAYS.get(d.strftime("%Y-%m-%d")) for d in days]
    return pd.DataFrame({
        "date": days.date,
        "is_working_day": [(d.weekday() < 5) and (h is None) for d, h in zip(days, holiday)],
        "holiday_name": holiday,
    })


# ------------------------------------------------------------------------------ material
def material_batches(cfg: SimulationConfig, working_days: list[pd.Timestamp], rng: np.random.Generator):
    """Batches of raw material per line and the batch each working day uses.

    Line A machines steel bar (a batch lasts ~3 working days), line B assembles component kits
    (~2 days). Line C tests what line B made, so it has no material batch of its own.
    In the bad-supplier window, SUP-03 delivers most of the steel bar (it won a larger share of
    the orders) - so its defective batches reach production often enough to matter.
    """
    bad_sup, bad_from, bad_to = ref.BAD_SUPPLIER
    plans = {
        "A": (["SUP-01", "SUP-02", "SUP-03"], [0.40, 0.25, 0.35], 3, "Steel bar"),
        "B": (["SUP-04", "SUP-05"], [0.6, 0.4], 2, "Components kit"),
    }
    rows, usage = [], {}
    n = 0
    for line, (suppliers, weights, days_per_batch, material) in plans.items():
        for i in range(0, len(working_days), days_per_batch):
            n += 1
            first_use = working_days[i]
            received = first_use - pd.Timedelta(days=int(rng.integers(1, 6)))
            p = weights
            if bad_sup in suppliers and pd.Timestamp(bad_from) <= received <= pd.Timestamp(bad_to):
                p = [0.8 if s == bad_sup else 0.2 / (len(suppliers) - 1) for s in suppliers]
            batch_id = f"BT{n:05d}"
            rows.append({
                "batch_id": batch_id, "supplier_id": rng.choice(suppliers, p=p), "material": material,
                "received_date": received.date(),
                "quantity_kg": round(float(rng.uniform(800, 1500)), 1),
            })
            for d in working_days[i:i + days_per_batch]:
                usage[(line, d)] = batch_id
    return pd.DataFrame(rows), usage


# ------------------------------------------------------------------------------ helpers
def _place_events(fixed, random_, rng) -> list[tuple[str, float, float]]:
    """Lay stops out in a shift without overlaps: (reason, start_min, end_min) from shift start."""
    out, cursor = [], 0.0
    for reason, dur in fixed:
        dur = min(dur, ref.SHIFT_LENGTH_MIN - cursor)
        if dur > 0:
            out.append((reason, cursor, cursor + dur))
            cursor += dur
    if random_ and cursor < ref.SHIFT_LENGTH_MIN:
        order = rng.permutation(len(random_))
        offsets = np.sort(rng.uniform(cursor, ref.SHIFT_LENGTH_MIN, len(random_)))
        prev_end = cursor
        for k, off in zip(order, offsets):
            reason, dur = random_[k]
            start = max(float(off), prev_end)
            end = min(start + dur, ref.SHIFT_LENGTH_MIN)
            if end - start >= 0.5:
                out.append((reason, start, end))
                prev_end = end
    return out


def _share_out_of_spec(mean_offset: float, sigma: float, half_tol: float) -> float:
    """Share of parts outside nominal +- half_tol when the process mean is off by mean_offset."""
    def cdf(x):
        return 0.5 * (1 + math.erf(x / math.sqrt(2)))
    return (1 - cdf((half_tol - mean_offset) / sigma)) + cdf((-half_tol - mean_offset) / sigma)


@dataclass
class _MachineState:
    speed: float
    shifts_since_tool: int = 0
    pm_offset: int = 0


@dataclass
class _Tables:
    runs: list = field(default_factory=list)
    events: list = field(default_factory=list)
    scrap: list = field(default_factory=list)
    measurements: list = field(default_factory=list)
    truth: list = field(default_factory=list)


# ------------------------------------------------------------------------------ simulation
def simulate_production(cfg: SimulationConfig, rng: np.random.Generator) -> dict[str, pd.DataFrame]:
    cal = calendar(cfg)
    working_days = [pd.Timestamp(d) for d in cal.loc[cal["is_working_day"], "date"]]
    batches, batch_usage = material_batches(cfg, working_days, rng)
    supplier_of = batches.set_index("batch_id")["supplier_id"]
    received = pd.to_datetime(batches.set_index("batch_id")["received_date"])
    bad_sup, bad_from, bad_to = ref.BAD_SUPPLIER
    bad_batches = set(supplier_of.index[(supplier_of == bad_sup)
                                        & (received >= bad_from) & (received <= bad_to)])

    machines = ref.MACHINES
    products = ref.PRODUCTS.set_index("product_id")
    cycle = ref.ROUTINGS.set_index(["product_id", "machine_type"])["ideal_cycle_s"]
    line_products = {"A": ["VB-100", "VB-200", "VB-300"], "B": ["AS-100", "AS-200", "AS-300"]}

    state = {}
    for i, m in enumerate(machines.itertuples(index=False)):
        speed = float(np.clip(rng.normal(cfg.speed_mean, cfg.speed_sd), 0.84, 0.95))
        if m.machine_id == ref.SLOW_MACHINE[0]:
            speed = ref.SLOW_MACHINE[1]
        state[m.machine_id] = _MachineState(speed=speed, shifts_since_tool=int(rng.integers(0, cfg.tool_life_shifts)),
                                            pm_offset=(3 * i) % cfg.pm_every_working_days)

    current = {"A": rng.choice(line_products["A"]), "B": rng.choice(line_products["B"])}
    wear_from, wear_to = (pd.Timestamp(x) for x in ref.WEAR_SKIP)
    failure_day = pd.Timestamp(ref.WEAR_FAILURE_DATE)
    short_from, short_to, short_line = ref.SHORTAGE_WEEK
    t = _Tables()

    for wd_idx, day in enumerate(working_days):
        for shift in ("M", "A", "N"):
            shift_start = day + pd.Timedelta(hours=ref.SHIFT_START_H[shift])
            # product decision per line (line C tests what line B builds)
            changed = {}
            for line in ("A", "B"):
                changed[line] = False
                if rng.random() < cfg.product_change_prob:
                    new = rng.choice([p for p in line_products[line] if p != current[line]])
                    current[line], changed[line] = new, True
            current["C"], changed["C"] = current["B"], changed["B"]

            for m in machines.itertuples(index=False):
                st = state[m.machine_id]
                product = current[m.line_id]
                run_id = f"{m.machine_id}_{day:%Y%m%d}_{shift}"
                fixed, random_ = [], []

                # ---- stops at the start of the shift
                if day.weekday() == 0 and shift == "M" and wd_idx > 0:
                    fixed.append(("STARTUP", float(rng.uniform(20, 40))))
                if changed[m.line_id]:
                    med = ref.CHANGEOVER_MEDIAN_MIN[m.line_id]
                    if shift == "N" and m.line_id == ref.NIGHT_CHANGEOVER_LINE[0]:
                        med *= ref.NIGHT_CHANGEOVER_LINE[1]
                    fixed.append(("CHANGEOVER", float(med * rng.lognormal(0, 0.25))))
                pm = shift == "A" and (wd_idx + st.pm_offset) % cfg.pm_every_working_days == 0
                if pm:
                    fixed.append(("PM", 120.0))

                is_grinder = m.machine_type == "GRINDING"
                wear_story = m.machine_id == ref.WEAR_MACHINE
                failure_shift = wear_story and day == failure_day
                if is_grinder:
                    skip = wear_story and wear_from <= day <= wear_to
                    if failure_shift and shift == "N":          # repaired: new spindle and new wheel
                        st.shifts_since_tool = 0
                        fixed.append(("TOOL_CHANGE", float(rng.uniform(15, 25))))
                    elif st.shifts_since_tool >= cfg.tool_life_shifts and not skip:
                        st.shifts_since_tool = 0
                        fixed.append(("TOOL_CHANGE", float(rng.uniform(15, 25))))

                # ---- quality of the grinding process this shift (tool wear)
                drift = cfg.drift_per_shift_mm * (st.shifts_since_tool + 0.5) if is_grinder else 0.0
                p_out = _share_out_of_spec(drift, cfg.process_sigma_mm, 0.01) if is_grinder else 0.0

                # ---- stops during the shift
                p_break = cfg.breakdown_prob_per_shift * (3.0 if p_out > 0.05 else 1.0)
                if failure_shift and shift in ("M", "A"):
                    fixed.append(("BRK_MECH", float(ref.SHIFT_LENGTH_MIN)))     # spindle failure
                elif failure_shift and shift == "N":
                    fixed.insert(0, ("BRK_MECH", 240.0))
                elif rng.random() < p_break:
                    random_.append((rng.choice(["BRK_MECH", "BRK_ELEC"], p=[0.7, 0.3]),
                                    float(min(cfg.breakdown_median_min * rng.lognormal(0, 0.8), 300))))
                minor_mean = cfg.minor_stops_per_shift * (1.1 if shift == "N" else 1.0)
                random_ += [("MINOR_STOP", float(rng.uniform(1, 6))) for _ in range(rng.poisson(minor_mean))]
                if m.line_id == short_line and pd.Timestamp(short_from) <= day <= pd.Timestamp(short_to) \
                        and rng.random() < 0.6:
                    random_.append(("MAT_SHORT", float(rng.uniform(30, 120))))
                if p_out > 0.02 and rng.random() < 0.7:
                    random_.append(("QUAL_CHECK", float(rng.uniform(15, 30))))

                events = _place_events(fixed, random_, rng)
                pm_min = sum(e - s for r, s, e in events if r == "PM")
                unplanned = sum(e - s for r, s, e in events if r != "PM")
                planned = ref.SHIFT_LENGTH_MIN - ref.PLANNED_BREAK_MIN - pm_min
                run_min = max(planned - unplanned, 0.0)
                for reason, s, e in events:
                    t.events.append((m.machine_id, shift_start + pd.Timedelta(minutes=s),
                                     shift_start + pd.Timedelta(minutes=e), reason))

                # ---- output
                speed = st.speed * (0.99 if shift == "N" else 1.0) + rng.normal(0, 0.01)
                ideal = cycle[(product, m.machine_type)]
                total = int(run_min * 60 / ideal * max(speed, 0.5))

                # ---- scrap
                batch = batch_usage.get((m.line_id, day))
                first_after_change = changed[m.line_id] or (day.weekday() == 0 and shift == "M")
                yield_factor = 1.6 if first_after_change else 1.0
                rates = {}
                if m.line_id == "A":
                    surface = ref.BASE_SCRAP["SURFACE"] * (5.0 if batch in bad_batches else 1.0)
                    rates["SURFACE"] = surface * (0.5 if is_grinder else 1.0)
                    if not is_grinder:
                        rates["BURR"] = ref.BASE_SCRAP["BURR"]
                    else:
                        rates["DIM_OOT"] = p_out
                elif m.line_id == "B" and m.machine_type in ("ASSEMBLY", "PRESS"):
                    rates["ASSEMBLY_FAIL"] = ref.BASE_SCRAP["ASSEMBLY_FAIL"]
                elif m.machine_type == "LASER":
                    rates["MARKING"] = ref.BASE_SCRAP["MARKING"]
                elif m.machine_type == "TEST":
                    rates["LEAK_FAIL"] = ref.BASE_SCRAP["LEAK_FAIL"]
                left, scrapped = total, 0
                for defect, rate in rates.items():
                    q = int(rng.binomial(left, min(rate * yield_factor, 0.95))) if left > 0 else 0
                    if q:
                        t.scrap.append((run_id, defect, q))
                        left -= q
                        scrapped += q

                t.runs.append((run_id, m.machine_id, day.date(), shift, product, batch if m.line_id != "C" else None,
                               planned, total, total - scrapped))
                t.truth.append((run_id, run_min, speed, drift, p_out))

                # ---- SPC subgroups on the grinders (only while the machine was running)
                if is_grinder and total > 0:
                    nominal = products.loc[product, "nominal_mm"]
                    n_sub = min(len(SUBGROUP_OFFSETS_MIN), max(1, int(run_min // 110)))
                    for k, off in enumerate(SUBGROUP_OFFSETS_MIN[:n_sub]):
                        mean = nominal + cfg.drift_per_shift_mm * (st.shifts_since_tool + off / ref.SHIFT_LENGTH_MIN)
                        ts = shift_start + pd.Timedelta(minutes=off)
                        for part in range(SUBGROUP_SIZE):
                            t.measurements.append((m.machine_id, run_id, ts + pd.Timedelta(seconds=40 * part),
                                                   f"{run_id}_{k + 1}", "DIAMETER",
                                                   round(float(rng.normal(mean, cfg.process_sigma_mm)), 4)))
                if is_grinder and total > 0:
                    st.shifts_since_tool += 1

    runs = pd.DataFrame(t.runs, columns=["run_id", "machine_id", "shift_date", "shift_code", "product_id",
                                         "batch_id", "planned_minutes", "total_count", "good_count"])
    runs["planned_minutes"] = runs["planned_minutes"].round(1)
    events = pd.DataFrame(t.events, columns=["machine_id", "start_ts", "end_ts", "reason_code"])
    events = events.sort_values(["start_ts", "machine_id"], kind="stable").reset_index(drop=True)
    events["start_ts"] = events["start_ts"].dt.round("s")
    events["end_ts"] = events["end_ts"].dt.round("s")
    events.insert(0, "event_id", [f"EV{i:06d}" for i in range(1, len(events) + 1)])
    measurements = pd.DataFrame(t.measurements, columns=["machine_id", "run_id", "measured_ts", "subgroup_id",
                                                         "characteristic", "value_mm"])
    measurements.insert(0, "measurement_id", np.arange(1, len(measurements) + 1))
    return {
        "calendar": cal,
        "material_batches": batches,
        "production_runs": runs,
        "downtime_events": events,
        "scrap": pd.DataFrame(t.scrap, columns=["run_id", "defect_code", "scrap_qty"]),
        "measurements": measurements,
        "_truth_runs": pd.DataFrame(t.truth, columns=["run_id", "run_minutes", "speed", "drift_mm", "p_out_of_spec"]),
    }
