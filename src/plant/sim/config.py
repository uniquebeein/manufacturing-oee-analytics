"""Simulation settings. Change them here (or from the CLI) - everything else is derived."""
from __future__ import annotations

from dataclasses import dataclass

import pandas as pd


@dataclass(frozen=True)
class SimulationConfig:
    start_date: str = "2026-01-01"
    n_days: int = 181                       # Jan - Jun 2026
    seed: int = 42

    # availability
    breakdown_prob_per_shift: float = 0.12  # chance that a machine breaks down in a shift
    breakdown_median_min: float = 50.0      # log-normal repair time
    minor_stops_per_shift: float = 6.0      # Poisson mean: jams, sensor faults (1-6 min each)
    product_change_prob: float = 0.25       # chance that a line switches product at shift start
    tool_life_shifts: int = 12              # grinding wheel dressed / changed every N run shifts
    pm_every_working_days: int = 20         # planned maintenance interval per machine

    # performance
    speed_mean: float = 0.89                # actual speed / ideal speed of a normal machine
    speed_sd: float = 0.02

    # quality (critical diameter on the grinders)
    process_sigma_mm: float = 0.0025        # short-term variation of the grinding process
    drift_per_shift_mm: float = 0.0002      # tool wear: mean grows each shift since the last tool change

    inject_data_quality_issues: bool = True

    @property
    def start(self) -> pd.Timestamp:
        return pd.Timestamp(self.start_date)

    @property
    def dates(self) -> pd.DatetimeIndex:
        return pd.date_range(self.start, periods=self.n_days, freq="D")
