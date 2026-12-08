"""Generate the plant's MES export (CSV) into data/raw.

    python scripts/generate_data.py                 # default: Jan-Jun 2026, seed 42, with DQ issues
    python scripts/generate_data.py --clean         # same data without injected problems
    python scripts/generate_data.py --days 30 --out data/sample
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from plant.sim.config import SimulationConfig  # noqa: E402
from plant.sim.simulate import simulate, write_csv  # noqa: E402


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--out", default=str(ROOT / "data" / "raw"))
    p.add_argument("--days", type=int, default=SimulationConfig.n_days)
    p.add_argument("--seed", type=int, default=SimulationConfig.seed)
    p.add_argument("--clean", action="store_true", help="do not inject data-quality problems")
    a = p.parse_args()

    cfg = SimulationConfig(n_days=a.days, seed=a.seed, inject_data_quality_issues=not a.clean)
    tables = simulate(cfg)
    write_csv(tables, a.out, truth_dir=Path(a.out) / "_truth")
    for name, df in tables.items():
        if not name.startswith("_"):
            print(f"{name:<18} {len(df):>7,} rows")
    print(f"data-quality issues injected: {len(tables['_dq_truth']):,}  ->  {a.out}")


if __name__ == "__main__":
    main()
