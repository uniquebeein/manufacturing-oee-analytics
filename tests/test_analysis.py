"""The analysis views: OEE arithmetic holds, and the analysis finds the stories hidden in the data."""
import duckdb
import pytest

from plant.db import build_database
from plant.sim import reference as ref
from plant.sim.config import SimulationConfig
from plant.sim.simulate import simulate, write_csv


@pytest.fixture(scope="module")
def con(tmp_path_factory):
    root = tmp_path_factory.mktemp("plant")
    write_csv(simulate(SimulationConfig()), root / "raw")
    build_database(root / "raw", root / "plant.duckdb")
    with duckdb.connect(str(root / "plant.duckdb"), read_only=True) as c:
        yield c


def one(con, sql):
    return con.execute(sql).fetchone()[0]


def test_a_times_p_times_q_is_oee_at_every_level(con):
    worst = one(con, "SELECT MAX(ABS(availability * performance * quality - oee)) FROM analysis.oee_by_machine")
    assert worst < 1e-12


def test_time_model_balances_for_every_run(con):
    worst = one(con, """
        SELECT MAX(ABS(planned_min - breakdown_loss_min - setup_loss_min - minor_stop_loss_min
                       - unknown_stop_loss_min - speed_loss_min - quality_loss_min - fully_productive_min))
        FROM analysis.run_time_model""")
    assert worst < 1e-9


def test_losses_never_exceed_planned_time(con):
    assert one(con, "SELECT COUNT(*) FROM analysis.run_time_model WHERE run_min < -1e-9") == 0


def test_six_big_losses_add_up_to_planned_time(con):
    gap = one(con, """
        SELECT SUM(CASE WHEN step = 0 THEN minutes ELSE -minutes END)
        FROM analysis.six_big_losses WHERE line_id = 'ALL' AND machine_id = 'ALL'""")
    assert abs(gap) < 1e-6


def test_pareto_cumulative_share_ends_at_100_percent(con):
    rows = con.execute("SELECT cumulative_share FROM analysis.downtime_pareto ORDER BY rank").fetchall()
    shares = [r[0] for r in rows]
    assert shares == sorted(shares) and shares[-1] == pytest.approx(1.0)


def test_slow_machine_has_the_lowest_performance(con):
    worst = one(con, "SELECT machine_id FROM analysis.oee_by_machine WHERE level = 'machine' ORDER BY performance LIMIT 1")
    assert worst == ref.SLOW_MACHINE[0]


def test_failure_split_over_shifts_is_glued_into_one(con):
    pieces, minutes = con.execute(f"""
        SELECT shift_pieces, repair_min FROM analysis.failures
        WHERE machine_id = '{ref.WEAR_MACHINE}' AND failure_start::DATE = DATE '{ref.WEAR_FAILURE_DATE}'
        """).fetchone()
    assert pieces == 3 and minutes > 900


def test_night_changeovers_on_line_b_are_longer(con):
    night, day = con.execute("""
        SELECT SUM(total_min) FILTER (WHERE shift_code = 'N') / SUM(events) FILTER (WHERE shift_code = 'N'),
               SUM(total_min) FILTER (WHERE shift_code <> 'N') / SUM(events) FILTER (WHERE shift_code <> 'N')
        FROM analysis.setup_times WHERE reason_code = 'CHANGEOVER' AND line_id = 'B'""").fetchone()
    assert night > 1.5 * day


def test_spc_signals_the_wear_before_the_failure(con):
    signal_days = one(con, f"""
        SELECT COUNT(*) FROM analysis.spc_daily
        WHERE machine_id = '{ref.WEAR_MACHINE}' AND rule1_signals >= 3
          AND day BETWEEN DATE '{ref.WEAR_FAILURE_DATE}' - 10 AND DATE '{ref.WEAR_FAILURE_DATE}' - 1""")
    normal_rate = one(con, """
        SELECT AVG(rule1::INT) FROM analysis.spc_signals WHERE subgroup_ts >= '2026-04-01'""")
    assert signal_days >= 5
    assert normal_rate < 0.02


def test_bad_supplier_batches_stand_out(con):
    bad, normal = con.execute(f"""
        SELECT AVG(surface_scrap_ppm) FILTER (WHERE supplier_id = '{ref.BAD_SUPPLIER[0]}'
                    AND received_date BETWEEN '{ref.BAD_SUPPLIER[1]}' AND '{ref.BAD_SUPPLIER[2]}'),
               AVG(surface_scrap_ppm) FILTER (WHERE NOT (supplier_id = '{ref.BAD_SUPPLIER[0]}'
                    AND received_date BETWEEN '{ref.BAD_SUPPLIER[1]}' AND '{ref.BAD_SUPPLIER[2]}'))
        FROM analysis.batch_quality""").fetchone()
    assert bad > 3 * normal


def test_rolled_throughput_yield_is_product_of_step_yields(con):
    rows = con.execute("SELECT fpy, plant_rty FROM analysis.yield_by_step").fetchall()
    product = 1.0
    for fpy, _ in rows:
        product *= fpy
    assert rows[0][1] == pytest.approx(product)
