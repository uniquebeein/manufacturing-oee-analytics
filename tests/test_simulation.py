"""The generator: grain, calendar, determinism and the stories hidden in the data."""
import pandas as pd
import pytest

from plant.sim import reference as ref
from plant.sim.config import SimulationConfig
from plant.sim.simulate import simulate


@pytest.fixture(scope="module")
def clean():
    return simulate(SimulationConfig(inject_data_quality_issues=False))


def test_same_seed_same_data():
    a = simulate(SimulationConfig(n_days=20))
    b = simulate(SimulationConfig(n_days=20))
    pd.testing.assert_frame_equal(a["downtime_events"], b["downtime_events"])
    pd.testing.assert_frame_equal(a["production_runs"], b["production_runs"])


def test_one_run_per_machine_and_shift_on_working_days_only(clean):
    runs, cal = clean["production_runs"], clean["calendar"]
    working = set(cal.loc[cal["is_working_day"], "date"])
    assert set(runs["shift_date"]) == working
    assert len(runs) == len(working) * len(ref.MACHINES) * 3
    assert runs["run_id"].is_unique


def test_no_production_on_holidays(clean):
    days = {str(d) for d in clean["production_runs"]["shift_date"].unique()}
    assert not days & set(ref.HOLIDAYS)


def test_counts_are_consistent(clean):
    runs = clean["production_runs"]
    scrap = clean["scrap"].groupby("run_id")["scrap_qty"].sum()
    r = runs.set_index("run_id")
    total = r["good_count"] + scrap.reindex(r.index, fill_value=0)
    assert (total == r["total_count"]).all()


def test_stops_stay_inside_their_shift(clean):
    ev = clean["downtime_events"]
    dur = (ev["end_ts"] - ev["start_ts"]).dt.total_seconds() / 60
    assert (dur > 0).all() and (dur <= ref.SHIFT_LENGTH_MIN).all()


def test_slow_machine_makes_fewer_parts_per_run_minute(clean):
    t = clean["_truth_runs"].merge(clean["production_runs"], on="run_id")
    speed = t.groupby("machine_id")["speed"].mean()
    assert speed[ref.SLOW_MACHINE[0]] == pytest.approx(ref.SLOW_MACHINE[1], abs=0.02)
    assert speed.drop(ref.SLOW_MACHINE[0]).min() > 0.83


def test_skipped_tool_changes_raise_dimensional_scrap_before_the_failure(clean):
    runs = clean["production_runs"].merge(clean["scrap"].query("defect_code == 'DIM_OOT'"), on="run_id", how="left")
    g = runs[runs["machine_id"] == ref.WEAR_MACHINE].copy()
    g["rate"] = g["scrap_qty"].fillna(0) / g["total_count"].where(g["total_count"] > 0)
    d = pd.to_datetime(g["shift_date"])
    before_failure = g[(d >= "2026-03-12") & (d < ref.WEAR_FAILURE_DATE)]["rate"].mean()
    normal = g[d < ref.WEAR_SKIP[0]]["rate"].mean()
    assert before_failure > 0.05 > 0.005 > normal


def test_spindle_failure_stops_the_grinder_for_two_shifts(clean):
    ev = clean["downtime_events"]
    day = ev[(ev["machine_id"] == ref.WEAR_MACHINE) & (ev["reason_code"] == "BRK_MECH")
             & (ev["start_ts"].dt.strftime("%Y-%m-%d") == ref.WEAR_FAILURE_DATE)]
    assert (day["end_ts"] - day["start_ts"]).sum() >= pd.Timedelta(hours=15)


def test_bad_supplier_batches_have_more_surface_scrap(clean):
    runs = clean["production_runs"].merge(clean["material_batches"], on="batch_id")
    runs = runs.merge(clean["scrap"].query("defect_code == 'SURFACE'"), on="run_id", how="left")
    sup, start, end = ref.BAD_SUPPLIER
    received = pd.to_datetime(runs["received_date"])
    bad = (runs["supplier_id"] == sup) & received.between(start, end)
    rate = runs.groupby(bad).apply(lambda x: x["scrap_qty"].sum() / x["total_count"].sum())
    assert rate[True] > 3 * rate[False]


def test_material_shortage_only_on_line_b_in_that_week(clean):
    ev = clean["downtime_events"].query("reason_code == 'MAT_SHORT'")
    start, end, line = ref.SHORTAGE_WEEK
    assert len(ev) > 0
    assert ev["machine_id"].str[0].eq(line).all()
    assert ev["start_ts"].between(start, pd.Timestamp(end) + pd.Timedelta(hours=30)).all()  # night shift ends 06:00 next day


def test_spc_subgroups_have_five_parts_on_grinders_only(clean):
    ms = clean["measurements"]
    assert set(ms["machine_id"]) == {"A-GR-01", "A-GR-02"}
    assert (ms.groupby("subgroup_id").size() == 5).all()
