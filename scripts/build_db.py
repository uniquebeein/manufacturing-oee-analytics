"""Build data/plant.duckdb from data/raw and write reports/data_quality_report.md.

    python scripts/build_db.py
    python scripts/build_db.py --raw data/sample --db data/sample.duckdb
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from plant.db import build_database, write_report  # noqa: E402


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--raw", default=str(ROOT / "data" / "raw"))
    p.add_argument("--db", default=str(ROOT / "data" / "plant.duckdb"))
    p.add_argument("--report", default=str(ROOT / "reports" / "data_quality_report.md"))
    a = p.parse_args()

    result = build_database(a.raw, a.db)
    write_report(a.db, a.report)
    print(result[["code", "table_name", "n_failed_raw", "n_failed_core", "status"]].to_string(index=False))
    print(f"\ndatabase: {a.db}\nreport:   {a.report}")


if __name__ == "__main__":
    main()
