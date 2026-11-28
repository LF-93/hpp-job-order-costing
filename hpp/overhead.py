"""Factory overhead (from the trial balance) and consumables, absorbed per kg of finished goods."""
from __future__ import annotations

import pandas as pd


def overhead_pool(tb_path, subcon_tariff_total: float, settings) -> dict:
    """Overhead to absorb = trial-balance overhead - subcontract cost already charged at tariff."""
    tb = pd.read_csv(tb_path)
    tb["net"] = tb["debit"] - tb["credit"]
    total = tb["net"].sum()
    subcon_cash = tb.loc[tb["account"] == settings.subcon_account, "net"].sum()
    return {
        "trial_balance": tb,
        "tb_total": total,
        "subcon_cash": subcon_cash,
        "pool": total - subcon_tariff_total,
    }


def absorb(finished: pd.DataFrame, consumables: pd.DataFrame, pool: float, printed_memos: set,
           master: pd.DataFrame) -> dict:
    """Spread overhead and consumables over finished goods by kg.

    Consumables issued by the printing division are charged only to finished
    goods of memos that went through printing; everything else is charged to
    all finished goods.
    """
    fg = finished.copy()
    fg["kg_basis"] = fg["qty"] * fg["sku"].map(master["kg_per_unit"]).fillna(0.0)
    total_kg = fg["kg_basis"].sum()
    fg["printed"] = fg["memo"].isin(printed_memos)
    printed_kg = fg.loc[fg["printed"], "kg_basis"].sum()

    cons = -consumables.groupby(consumables["division"].eq("printing"))["value"].sum()
    cons_print = float(cons.get(True, 0.0))
    cons_other = float(cons.get(False, 0.0))
    if printed_kg == 0:  # nothing printed this month: share printing consumables with all output
        cons_other, cons_print = cons_other + cons_print, 0.0

    unabsorbed = 0.0
    if total_kg == 0:  # no output this month: nothing to absorb into
        unabsorbed = pool + cons_other + cons_print
        fg["overhead"] = fg["consumables"] = 0.0
        rates = {"overhead_per_kg": 0.0, "consumables_all_per_kg": 0.0, "consumables_printed_per_kg": 0.0}
    else:
        r_oh = pool / total_kg
        r_all = cons_other / total_kg
        r_print = cons_print / printed_kg if printed_kg else 0.0
        fg["overhead"] = fg["kg_basis"] * r_oh
        fg["consumables"] = fg["kg_basis"] * r_all + fg["kg_basis"].where(fg["printed"], 0.0) * r_print
        rates = {"overhead_per_kg": r_oh, "consumables_all_per_kg": r_all, "consumables_printed_per_kg": r_print}
    fg["value"] = fg["material_value"] + fg["overhead"] + fg["consumables"]
    return {"finished": fg, "rates": rates, "unabsorbed": unabsorbed,
            "consumables_total": cons_print + cons_other}
