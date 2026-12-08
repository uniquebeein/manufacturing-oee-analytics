"""Run the whole simulation and write the MES export as CSV files."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from . import reference as ref
from .config import SimulationConfig
from .production import simulate_production
from .quality import inject

# raw CSV files, in the order they are loaded
MASTER_TABLES = {
    "lines": ref.LINES, "machines": ref.MACHINES, "products": ref.PRODUCTS, "routings": ref.ROUTINGS,
    "shifts": ref.SHIFTS, "downtime_reasons": ref.DOWNTIME_REASONS, "defect_types": ref.DEFECT_TYPES,
    "suppliers": ref.SUPPLIERS,
}
TRANSACTION_TABLES = ["calendar", "material_batches", "production_runs", "downtime_events", "scrap",
                      "measurements"]


def simulate(cfg: SimulationConfig | None = None) -> dict[str, pd.DataFrame]:
    """All tables of the plant. Keys starting with "_" are the hidden truth (not exported as data)."""
    cfg = cfg or SimulationConfig()
    rng = np.random.default_rng(cfg.seed)
    tables = {k: v.copy() for k, v in MASTER_TABLES.items()}
    tables.update(simulate_production(cfg, rng))
    if cfg.inject_data_quality_issues:
        tables = inject(tables, rng)
    else:
        tables["_dq_truth"] = pd.DataFrame(columns=["table_name", "record_key", "issue"])
    return tables


def write_csv(tables: dict[str, pd.DataFrame], out_dir: str | Path, truth_dir: str | Path | None = None) -> None:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    for name, df in tables.items():
        if name.startswith("_"):
            if truth_dir is not None:
                Path(truth_dir).mkdir(parents=True, exist_ok=True)
                df.to_csv(Path(truth_dir) / f"{name.lstrip('_')}.csv", index=False)
            continue
        df.to_csv(out_dir / f"{name}.csv", index=False, date_format="%Y-%m-%d %H:%M:%S")
