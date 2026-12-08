"""Build the DuckDB database from the raw CSV export and run the data-quality checks.

raw      : the export loaded as is (sql/raw/load_raw.sql)
core     : the clean model with keys and rules (sql/schema.sql), filled by sql/clean/*.sql
meta     : the data-quality results
analysis : views for OEE, losses, reliability, quality and SPC (sql/analysis/*.sql)
mart     : flat tables for Tableau (sql/marts/marts.sql), exported to CSV by export_marts()
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

import duckdb
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
SQL_DIR = ROOT / "sql"
TABLES = ["lines", "machines", "products", "routings", "shifts", "downtime_reasons", "defect_types",
          "suppliers", "calendar", "material_batches", "production_runs", "downtime_events", "scrap",
          "measurements"]


@dataclass(frozen=True)
class Check:
    code: str
    table: str
    description: str
    sql: str


def run_sql_file(con: duckdb.DuckDBPyConnection, path: Path, **params: str) -> None:
    sql = path.read_text()
    for key, value in params.items():
        sql = sql.replace("{" + key + "}", value)
    con.execute(sql)


def load_checks(path: Path = SQL_DIR / "checks" / "checks.sql") -> list[Check]:
    header = re.compile(r"^-- check: (\w+) \| (\w+) \| (.+)$", re.M)
    text = path.read_text()
    marks = list(header.finditer(text))
    checks = []
    for i, m in enumerate(marks):
        end = marks[i + 1].start() if i + 1 < len(marks) else len(text)
        checks.append(Check(m[1], m[2], m[3].strip(), text[m.end():end].strip()))
    return checks


def run_checks(con: duckdb.DuckDBPyConnection, schema: str, checks: list[Check] | None = None) -> pd.DataFrame:
    rows = []
    for c in checks or load_checks():
        n_checked, n_failed = con.execute(c.sql.replace("{s}", schema)).fetchone()
        rows.append((c.code, c.table, c.description, n_checked, n_failed))
    return pd.DataFrame(rows, columns=["code", "table_name", "description", "n_checked", "n_failed"])


def compare_checks(raw: pd.DataFrame, core: pd.DataFrame) -> pd.DataFrame:
    out = raw.merge(core[["code", "n_checked", "n_failed"]], on="code", suffixes=("_raw", "_core"))
    out["status"] = "OK"
    out.loc[out["n_failed_raw"] > 0, "status"] = "FIXED"
    out.loc[out["n_failed_core"] > 0, "status"] = "FLAGGED"
    return out


def build_database(raw_dir: str | Path, db_path: str | Path) -> pd.DataFrame:
    """(Re)build the database from scratch. Returns the data-quality results."""
    db_path, raw_dir = Path(db_path), Path(raw_dir).resolve()
    db_path.parent.mkdir(parents=True, exist_ok=True)
    for f in (db_path, db_path.with_suffix(db_path.suffix + ".wal")):
        f.unlink(missing_ok=True)
    with duckdb.connect(str(db_path)) as con:
        run_sql_file(con, SQL_DIR / "raw" / "load_raw.sql", raw_dir=raw_dir.as_posix())
        run_sql_file(con, SQL_DIR / "schema.sql")
        for f in sorted((SQL_DIR / "clean").glob("*.sql")):
            run_sql_file(con, f)
        result = compare_checks(run_checks(con, "raw"), run_checks(con, "core"))
        con.execute("CREATE SCHEMA meta")
        con.register("dq", result)
        con.execute("CREATE TABLE meta.dq_results AS SELECT * FROM dq")
        build_analysis(con)
    return result


def build_analysis(con: duckdb.DuckDBPyConnection) -> None:
    """Create (or replace) the analysis views on top of core."""
    for f in sorted((SQL_DIR / "analysis").glob("*.sql")):
        run_sql_file(con, f)
    run_sql_file(con, SQL_DIR / "marts" / "marts.sql")


def export_marts(db_path: str | Path, out_dir: str | Path) -> pd.DataFrame:
    """Write every view of schema mart to <out_dir>/<name>.csv. Returns name and row count."""
    out_dir = Path(out_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    rows = []
    with duckdb.connect(str(db_path), read_only=True) as con:
        names = [r[0] for r in con.execute(
            "SELECT view_name FROM duckdb_views() WHERE schema_name = 'mart' ORDER BY view_name").fetchall()]
        for name in names:
            path = out_dir / f"{name}.csv"
            con.execute(f"COPY (SELECT * FROM mart.{name}) TO '{path.as_posix()}' (HEADER, DELIMITER ',')")
            rows.append((name, con.execute(f"SELECT COUNT(*) FROM mart.{name}").fetchone()[0]))
    return pd.DataFrame(rows, columns=["mart", "rows"])


def row_counts(con: duckdb.DuckDBPyConnection) -> pd.DataFrame:
    rows = [(t, con.execute(f"SELECT COUNT(*) FROM raw.{t}").fetchone()[0],
             con.execute(f"SELECT COUNT(*) FROM core.{t}").fetchone()[0]) for t in TABLES]
    return pd.DataFrame(rows, columns=["table_name", "raw_rows", "core_rows"])


def repairs(con: duckdb.DuckDBPyConnection) -> pd.DataFrame:
    """What the cleaning step changed, row by row counts."""
    q = {
        "total_count rebuilt as good + scrap": "SELECT COUNT(*) FROM core.production_runs WHERE total_imputed",
        "downtime reason set to UNKNOWN": "SELECT COUNT(*) FROM core.downtime_events WHERE reason_missing",
        "machine id normalized": "SELECT COUNT(*) FROM raw.downtime_events "
                                 "WHERE machine_id <> REPLACE(UPPER(TRIM(machine_id)), '_', '-')",
        "start / end swapped back": "SELECT COUNT(*) FROM raw.downtime_events WHERE end_ts < start_ts",
        "duplicate stops removed": "SELECT (SELECT COUNT(*) FROM raw.downtime_events) "
                                   "- (SELECT COUNT(*) FROM core.downtime_events)",
        "overlapping stops cut": "SELECT COUNT(*) FROM core.downtime_events c JOIN raw.downtime_events r "
                                 "USING (event_id) WHERE c.end_ts < GREATEST(r.start_ts, r.end_ts)",
        "measurement converted from um to mm": "SELECT COUNT(*) FROM core.measurements WHERE unit_fixed",
    }
    return pd.DataFrame([(k, con.execute(v).fetchone()[0]) for k, v in q.items()], columns=["repair", "rows"])


def write_report(db_path: str | Path, out_path: str | Path) -> None:
    with duckdb.connect(str(db_path), read_only=True) as con:
        dq = con.execute("SELECT * FROM meta.dq_results").df()
        counts, fixes = row_counts(con), repairs(con)
    summary = dq["status"].value_counts().reindex(["OK", "FIXED", "FLAGGED"], fill_value=0)
    table = dq[["code", "table_name", "description", "n_failed_raw", "n_failed_core", "status"]]
    md = [
        "# Data-quality report",
        "",
        "Generated by `scripts/build_db.py`. Every check runs on the raw export and on the cleaned `core` "
        "schema with the same SQL (`sql/checks/checks.sql`).",
        "",
        f"**{len(dq)} checks: {summary['OK']} OK, {summary['FIXED']} fixed by cleaning, "
        f"{summary['FLAGGED']} still failing.**",
        "",
        "- **OK** - no problem in the export",
        "- **FIXED** - problem in the export, repaired in `core` (see `sql/clean/`)",
        "- **FLAGGED** - problem still present in `core`",
        "",
        "## Checks",
        "",
        table.to_markdown(index=False),
        "",
        "## What the cleaning changed",
        "",
        fixes.to_markdown(index=False),
        "",
        "## Row counts",
        "",
        counts.to_markdown(index=False),
        "",
    ]
    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    Path(out_path).write_text("\n".join(md))
