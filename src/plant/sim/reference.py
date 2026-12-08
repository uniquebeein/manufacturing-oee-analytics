"""Master data of the fictional plant: lines, machines, products, routings, reasons, suppliers.

Names are generic on purpose - the plant and its suppliers are fictional.
"""
from __future__ import annotations

import pandas as pd

LINES = pd.DataFrame([
    ("A", "Line A - Machining", "Turning and grinding of valve bodies"),
    ("B", "Line B - Assembly", "Assembly, press-fit and laser marking"),
    ("C", "Line C - Testing", "End-of-line leak test and packing"),
], columns=["line_id", "line_name", "process"])

MACHINES = pd.DataFrame([
    ("A-TU-01", "A", "TURNING", "CNC lathe 1", 2016),
    ("A-TU-02", "A", "TURNING", "CNC lathe 2", 2019),
    ("A-GR-01", "A", "GRINDING", "Cylindrical grinder 1", 2015),
    ("A-GR-02", "A", "GRINDING", "Cylindrical grinder 2", 2018),
    ("B-AS-01", "B", "ASSEMBLY", "Assembly station 1", 2020),
    ("B-AS-02", "B", "ASSEMBLY", "Assembly station 2", 2017),
    ("B-PR-01", "B", "PRESS", "Press-fit station", 2020),
    ("B-LM-01", "B", "LASER", "Laser marking", 2021),
    ("C-TB-01", "C", "TEST", "Leak test bench 1", 2018),
    ("C-TB-02", "C", "TEST", "Leak test bench 2", 2022),
    ("C-PK-01", "C", "PACKING", "Packing station", 2019),
], columns=["machine_id", "line_id", "machine_type", "description", "install_year"])

# critical characteristic (diameter) is specified for the machined valve bodies only
PRODUCTS = pd.DataFrame([
    ("VB-100", "Valve body 100", "VALVE_BODY", "A", 12.0, 11.99, 12.01),
    ("VB-200", "Valve body 200", "VALVE_BODY", "A", 14.0, 13.99, 14.01),
    ("VB-300", "Valve body 300", "VALVE_BODY", "A", 16.0, 15.99, 16.01),
    ("AS-100", "Valve assembly 100", "ASSEMBLY", "B", None, None, None),
    ("AS-200", "Valve assembly 200", "ASSEMBLY", "B", None, None, None),
    ("AS-300", "Valve assembly 300", "ASSEMBLY", "B", None, None, None),
], columns=["product_id", "description", "family", "line_id", "nominal_mm", "lsl_mm", "usl_mm"])

# ideal cycle time (seconds per part) of each product on each machine type
_CYCLE = {
    "TURNING": (42, 48, 55), "GRINDING": (35, 38, 44),
    "ASSEMBLY": (30, 33, 36), "PRESS": (20, 21, 22), "LASER": (14, 15, 16),
    "TEST": (50, 55, 60), "PACKING": (12, 12, 13),
}
_FAMILY_OF_TYPE = {"TURNING": "VB", "GRINDING": "VB"}
ROUTINGS = pd.DataFrame(
    [(f"{_FAMILY_OF_TYPE.get(mt, 'AS')}-{100 * (i + 1)}", mt, float(c))
     for mt, cycles in _CYCLE.items() for i, c in enumerate(cycles)],
    columns=["product_id", "machine_type", "ideal_cycle_s"])

SHIFTS = pd.DataFrame([
    ("M", "Morning", "06:00", "14:00", 30),
    ("A", "Afternoon", "14:00", "22:00", 30),
    ("N", "Night", "22:00", "06:00", 30),
], columns=["shift_code", "shift_name", "start_time", "end_time", "planned_break_min"])
SHIFT_START_H = {"M": 6, "A": 14, "N": 22}
SHIFT_LENGTH_MIN = 480
PLANNED_BREAK_MIN = 30

# loss_type follows the "six big losses" of OEE; planned stops are excluded from planned time
DOWNTIME_REASONS = pd.DataFrame([
    ("BRK_MECH", "Breakdown - mechanical", "Breakdown", "Equipment failure", False),
    ("BRK_ELEC", "Breakdown - electrical", "Breakdown", "Equipment failure", False),
    ("CHANGEOVER", "Product changeover", "Setup", "Setup and adjustments", False),
    ("STARTUP", "Start-up after weekend", "Setup", "Setup and adjustments", False),
    ("TOOL_CHANGE", "Tool / wheel change", "Setup", "Setup and adjustments", False),
    ("QUAL_CHECK", "Quality check and adjustment", "Quality", "Setup and adjustments", False),
    ("MINOR_STOP", "Minor stop (jam, sensor)", "Minor stop", "Idling and minor stops", False),
    ("MAT_SHORT", "Material shortage", "External", "Idling and minor stops", False),
    ("UNKNOWN", "Reason not entered", "Unknown", "Unknown", False),
    ("PM", "Planned maintenance", "Planned", "Planned stop", True),
], columns=["reason_code", "description", "category", "loss_type", "is_planned"])

DEFECT_TYPES = pd.DataFrame([
    ("DIM_OOT", "Diameter out of tolerance", "A"),
    ("SURFACE", "Surface damage", "A"),
    ("BURR", "Burr", "A"),
    ("ASSEMBLY_FAIL", "Missing or misfit component", "B"),
    ("MARKING", "Unreadable marking", "B"),
    ("LEAK_FAIL", "Leak test failed", "C"),
], columns=["defect_code", "description", "line_id"])

SUPPLIERS = pd.DataFrame([
    ("SUP-01", "Supplier 01", "CZ", "Steel bar"),
    ("SUP-02", "Supplier 02", "DE", "Steel bar"),
    ("SUP-03", "Supplier 03", "PL", "Steel bar"),
    ("SUP-04", "Supplier 04", "CZ", "Components kit"),
    ("SUP-05", "Supplier 05", "SK", "Components kit"),
], columns=["supplier_id", "supplier_name", "country", "material"])

# Czech public holidays in the period - the plant does not run
HOLIDAYS = {
    "2026-01-01": "New Year's Day",
    "2026-04-03": "Good Friday",
    "2026-04-06": "Easter Monday",
    "2026-05-01": "Labour Day",
    "2026-05-08": "Liberation Day",
}

# ---------------------------------------------------------------- the stories hidden in the data
SLOW_MACHINE = ("B-AS-02", 0.82)                        # runs, but at 82 % of ideal speed
WEAR_MACHINE = "A-GR-02"                                # tool changes skipped -> drift -> failure
WEAR_SKIP = ("2026-03-02", "2026-03-19")                # tool changes not done in this window
WEAR_FAILURE_DATE = "2026-03-19"                        # spindle failure after the drift
BAD_SUPPLIER = ("SUP-03", "2026-02-09", "2026-03-13")   # bar batches with surface defects
SHORTAGE_WEEK = ("2026-04-13", "2026-04-17", "B")       # component shortage on line B
NIGHT_CHANGEOVER_LINE = ("B", 1.7)                      # night-shift changeovers take 70 % longer
CHANGEOVER_MEDIAN_MIN = {"A": 35.0, "B": 25.0, "C": 15.0}
BASE_SCRAP = {                                          # defect -> rate per part (normal conditions)
    "SURFACE": 0.004, "BURR": 0.003,
    "ASSEMBLY_FAIL": 0.005, "MARKING": 0.002, "LEAK_FAIL": 0.010,
}
