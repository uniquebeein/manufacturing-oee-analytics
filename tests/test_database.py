"""The DuckDB build: the checks find exactly the injected problems and the cleaning repairs them."""
import duckdb
import pytest

from plant.db import build_database, load_checks
from plant.sim.config import SimulationConfig
from plant.sim.simulate import simulate, write_csv


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    root = tmp_path_factory.mktemp("plant")
    tables = simulate(SimulationConfig())
    write_csv(tables, root / "raw")
    result = build_database(root / "raw", root / "plant.duckdb").set_index("code")
    truth = tables["_dq_truth"]["issue"].value_counts()
    return result, truth, root / "plant.duckdb"


def test_checks_file_parses():
    codes = [c.code for c in load_checks()]
    assert len(codes) == len(set(codes)) >= 20


def test_nothing_fails_after_cleaning(built):
    result, _, _ = built
    assert (result["n_failed_core"] == 0).all(), result[result["n_failed_core"] > 0]


@pytest.mark.parametrize("code, issue", [
    ("PR04", "missing_total"),
    ("PR05", "counter_reset"),
    ("DT03", "machine_id_format"),
    ("DT04", "swapped_times"),
    ("MS01", "unit_micrometres"),
])
def test_raw_checks_find_exactly_the_injected_rows(built, code, issue):
    result, truth, _ = built
    assert result.loc[code, "n_failed_raw"] == truth[issue]


def test_cleaning_repairs_match_the_injected_rows(built):
    _, truth, db = built
    with duckdb.connect(str(db), read_only=True) as con:
        removed = con.execute("SELECT (SELECT COUNT(*) FROM raw.downtime_events) "
                              "- (SELECT COUNT(*) FROM core.downtime_events)").fetchone()[0]
        unknown = con.execute("SELECT COUNT(*) FROM core.downtime_events WHERE reason_missing").fetchone()[0]
        imputed = con.execute("SELECT COUNT(*) FROM core.production_runs WHERE total_imputed").fetchone()[0]
    assert removed == truth["duplicate_event"]
    assert unknown == truth["missing_reason"]
    assert imputed == truth["missing_total"] + truth["counter_reset"]


def test_every_stop_belongs_to_a_run_and_fits_in_it(built):
    _, _, db = built
    with duckdb.connect(str(db), read_only=True) as con:
        over = con.execute("""
            SELECT COUNT(*) FROM (
                SELECT run_id, SUM(duration_min) AS m FROM core.downtime_events GROUP BY run_id)
            WHERE m > 480.01""").fetchone()[0]
    assert over == 0


def test_clean_export_passes_every_check(tmp_path):
    write_csv(simulate(SimulationConfig(n_days=21, inject_data_quality_issues=False)), tmp_path / "raw")
    result = build_database(tmp_path / "raw", tmp_path / "plant.duckdb")
    assert (result["status"] == "OK").all(), result[result["status"] != "OK"]
