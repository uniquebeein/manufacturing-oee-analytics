"""Export the Tableau marts (schema mart in data/plant.duckdb) to data/marts/*.csv.

    python scripts/export_marts.py
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from plant.db import export_marts  # noqa: E402


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--db", default=str(ROOT / "data" / "plant.duckdb"))
    p.add_argument("--out", default=str(ROOT / "data" / "marts"))
    a = p.parse_args()
    print(export_marts(a.db, a.out).to_string(index=False))
    print(f"-> {a.out}")


if __name__ == "__main__":
    main()
