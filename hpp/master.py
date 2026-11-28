"""Item master: clean the item list and decide how each item is valued."""
from __future__ import annotations

import pandas as pd

TYPES = {
    "rm": "raw material (jumbo roll)",
    "sp": "supporting material / consumable",
    "fg": "finished goods",
    "wip": "intermediate (printed jumbo inside a job order)",
}


def load_master(path) -> pd.DataFrame:
    """Read the item master and add derived columns.

    Required columns: sku, description, type, uom, valuation_unit,
    remark, length_m, width_mm, gsm, kg_per_unit.
    """
    m = pd.read_csv(path)
    for col in ["type", "uom", "valuation_unit", "remark"]:
        m[col] = m[col].fillna("").astype(str).str.strip().str.lower()
    # An empty remark would make the item disappear from grouped reports.
    m.loc[m["remark"].isin(["", "0", "nan"]), "remark"] = "other"
    for col in ["length_m", "width_mm", "gsm", "kg_per_unit"]:
        m[col] = pd.to_numeric(m[col], errors="coerce").fillna(0.0)
    m["area_m2"] = m["length_m"] * m["width_mm"] / 1000.0
    bad = m.loc[~m["type"].isin(TYPES), "sku"].tolist()
    if bad:
        raise ValueError(f"Unknown item type for: {bad}")
    bad = m.loc[~m["valuation_unit"].isin(["unit", "kg"]), "sku"].tolist()
    if bad:
        raise ValueError(f"valuation_unit must be 'unit' or 'kg' for: {bad}")
    return m.set_index("sku")


def valuation_qty(df: pd.DataFrame, master: pd.DataFrame, unit_col="qty", kg_col="kg") -> pd.Series:
    """Quantity in the unit an item is valued in (units or kg)."""
    unit = df["sku"].map(master["valuation_unit"])
    return df[unit_col].where(unit == "unit", df[kg_col])
