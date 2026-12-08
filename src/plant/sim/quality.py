"""Realistic data-quality problems of an MES export, injected on purpose.

Every injected problem is logged in a "truth" table (table, key, issue) so the tests can prove that
the SQL checks find exactly these rows and the cleaning step repairs them.

| issue               | table            | what happens in real plants                                   |
|---------------------|------------------|---------------------------------------------------------------|
| duplicate_event     | downtime_events  | the same stop is sent twice after a network retry             |
| overlapping_event   | downtime_events  | operator closes a stop late, it overlaps the next one         |
| swapped_times       | downtime_events  | start and end typed in the wrong fields                        |
| missing_reason      | downtime_events  | operator never picked a reason code                            |
| machine_id_format   | downtime_events  | id typed by hand: lower case, underscores, trailing space      |
| counter_reset       | production_runs  | PLC counter reset mid-shift: good_count > total_count          |
| missing_total       | production_runs  | counter value not transferred                                  |
| unit_micrometres    | measurements     | gauge set to um instead of mm                                  |
"""
from __future__ import annotations

import numpy as np
import pandas as pd

RATES = {
    "duplicate_event": 0.010,
    "overlapping_event": 0.005,
    "swapped_times": 0.002,
    "missing_reason": 0.020,
    "machine_id_format": 0.010,
    "counter_reset": 0.003,
    "missing_total": 0.002,
    "unit_micrometres": 0.001,
}


def _pick(rng: np.random.Generator, index: pd.Index, rate: float) -> pd.Index:
    n = max(1, int(round(len(index) * rate)))
    return pd.Index(rng.choice(index.to_numpy(), size=min(n, len(index)), replace=False))


def inject(tables: dict[str, pd.DataFrame], rng: np.random.Generator) -> dict[str, pd.DataFrame]:
    """Return copies of the tables with problems injected, plus `_dq_truth`."""
    ev = tables["downtime_events"].copy()
    runs = tables["production_runs"].copy()
    ms = tables["measurements"].copy()
    truth: list[tuple[str, str, str]] = []

    # --- downtime events -------------------------------------------------------------------
    # overlaps: stretch an event past the start of the next stop on the same machine
    ev = ev.sort_values(["machine_id", "start_ts"]).reset_index(drop=True)
    nxt_start = ev.groupby("machine_id")["start_ts"].shift(-1)
    nxt_end = ev.groupby("machine_id")["end_ts"].shift(-1)
    # only stops followed closely by another one (a stop closed late runs into the next stop)
    gap_ok = (nxt_start.notna() & ((nxt_start - ev["end_ts"]) <= pd.Timedelta(minutes=10))
              & ((nxt_end - nxt_start) > pd.Timedelta(minutes=2)))
    for i in _pick(rng, ev.index[gap_ok], RATES["overlapping_event"]):
        room = (nxt_end[i] - nxt_start[i]).total_seconds() / 60
        ev.loc[i, "end_ts"] = nxt_start[i] + pd.Timedelta(minutes=round(float(rng.uniform(0.5, min(room, 10.0) - 0.5)), 2))
        ev.loc[i, "end_ts"] = ev.loc[i, "end_ts"].round("s")
        truth.append(("downtime_events", ev.loc[i, "event_id"], "overlapping_event"))
    taken = set(ev.index[ev["event_id"].isin({k for _, k, _ in truth})])

    free = ev.index.difference(list(taken))
    swap = _pick(rng, free, RATES["swapped_times"])
    starts, ends = ev.loc[swap, "start_ts"].copy(), ev.loc[swap, "end_ts"].copy()
    ev.loc[swap, "start_ts"], ev.loc[swap, "end_ts"] = ends, starts
    truth += [("downtime_events", e, "swapped_times") for e in ev.loc[swap, "event_id"]]
    taken.update(swap)

    for i in _pick(rng, ev.index, RATES["missing_reason"]):
        ev.loc[i, "reason_code"] = None
        truth.append(("downtime_events", ev.loc[i, "event_id"], "missing_reason"))

    # duplicates: a second copy of the event with the next free id (copies of clean events only)
    free = ev.index.difference(list(taken))
    dup_src = _pick(rng, free, RATES["duplicate_event"])
    dups = ev.loc[dup_src].copy()
    last = int(ev["event_id"].str[2:].astype(int).max())
    dups["event_id"] = [f"EV{last + k:06d}" for k in range(1, len(dups) + 1)]
    truth += [("downtime_events", e, "duplicate_event") for e in dups["event_id"]]
    ev = pd.concat([ev, dups], ignore_index=True)

    # hand-typed machine ids
    variants = [str.lower, lambda s: s.replace("-", "_") + " ", lambda s: " " + s]
    for k, i in enumerate(_pick(rng, ev.index, RATES["machine_id_format"])):
        ev.loc[i, "machine_id"] = variants[k % len(variants)](ev.loc[i, "machine_id"])
        truth.append(("downtime_events", ev.loc[i, "event_id"], "machine_id_format"))

    ev = ev.sort_values(["start_ts", "event_id"]).reset_index(drop=True)

    # --- production counters ---------------------------------------------------------------
    producing = runs.index[runs["good_count"] > 50]
    reset = _pick(rng, producing, RATES["counter_reset"])
    runs["total_count"] = runs["total_count"].astype("Int64")
    for i in reset:
        runs.loc[i, "total_count"] = int(rng.integers(1, runs.loc[i, "good_count"] // 2))
        truth.append(("production_runs", runs.loc[i, "run_id"], "counter_reset"))
    for i in _pick(rng, producing.difference(reset), RATES["missing_total"]):
        runs.loc[i, "total_count"] = pd.NA
        truth.append(("production_runs", runs.loc[i, "run_id"], "missing_total"))

    # --- measurements ----------------------------------------------------------------------
    for i in _pick(rng, ms.index, RATES["unit_micrometres"]):
        ms.loc[i, "value_mm"] = round(ms.loc[i, "value_mm"] * 1000, 1)
        truth.append(("measurements", str(ms.loc[i, "measurement_id"]), "unit_micrometres"))

    out = dict(tables)
    out.update(downtime_events=ev, production_runs=runs, measurements=ms,
               _dq_truth=pd.DataFrame(truth, columns=["table_name", "record_key", "issue"]))
    return out
