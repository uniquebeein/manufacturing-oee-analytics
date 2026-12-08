"""The Tableau marts give the same numbers as the SQL analysis."""
import duckdb
import pandas as pd
import pytest

from plant.db import build_database, export_marts
from plant.sim.config import SimulationConfig
from plant.sim.simulate import simulate, write_csv


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    root = tmp_path_factory.mktemp("plant")
    write_csv(simulate(SimulationConfig(n_days=60)), root / "raw")
    build_database(root / "raw", root / "plant.duckdb")
    counts = export_marts(root / "plant.duckdb", root / "marts").set_index("mart")["rows"]
    marts = {name: pd.read_csv(root / "marts" / f"{name}.csv") for name in counts.index}
    con = duckdb.connect(str(root / "plant.duckdb"), read_only=True)
    yield marts, counts, con
    con.close()


def test_every_mart_is_exported_with_all_rows(built):
    marts, counts, _ = built
    assert set(marts) == {"runs", "losses", "stops", "reliability", "scrap", "batches", "spc"}
    for name, df in marts.items():
        assert len(df) == counts[name] > 0


def test_oee_from_runs_csv_matches_sql(built):
    marts, _, con = built
    r = marts["runs"]
    oee_csv = r["fully_productive_min"].sum() / r["planned_min"].sum()
    oee_sql = con.execute("SELECT oee FROM analysis.oee_by_machine WHERE level = 'plant'").fetchone()[0]
    assert oee_csv == pytest.approx(oee_sql, abs=1e-4)


def test_losses_csv_adds_up_to_planned_time_per_run(built):
    marts, _, _ = built
    per_run = marts["losses"].groupby("run_id")["minutes"].sum()
    planned = marts["runs"].set_index("run_id")["planned_min"]
    assert (per_run.reindex(planned.index) - planned).abs().max() < 0.05


def test_stops_csv_holds_every_unplanned_stop(built):
    marts, _, con = built
    n = con.execute("""SELECT COUNT(*) FROM core.downtime_events JOIN core.downtime_reasons USING (reason_code)
                       WHERE NOT is_planned""").fetchone()[0]
    assert len(marts["stops"]) == n
    assert "PM" not in set(marts["stops"]["reason_code"])


def test_scrap_csv_matches_run_counts(built):
    marts, _, _ = built
    assert marts["scrap"]["scrap_qty"].sum() == marts["runs"]["scrap_count"].sum()
