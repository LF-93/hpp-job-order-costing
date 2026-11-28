"""Subcontract processing (send-out / receive-back per purchase order).

Material sent to a subcontractor (MO) leaves stock at average cost and is
accumulated per purchase order. What comes back (MH) takes that cost in
proportion to area, plus a processing tariff:
  * cut jumbo (raw material): tariff per kg of output
  * finished goods (finishing service): tariff per unit of output
When an order is closed, any value left on it is spread over that month's
receipts of the same order (or expensed when nothing came back that month).
"""
from __future__ import annotations

import pandas as pd

STATE_COLS = ["po", "sent_value", "sent_area", "returned_value", "closed"]


def empty_state() -> pd.DataFrame:
    return pd.DataFrame(columns=STATE_COLS).astype({"closed": bool})


def process(mv: pd.DataFrame, avg_price: pd.Series, master: pd.DataFrame, orders: pd.DataFrame,
            state: pd.DataFrame, month_end: pd.Timestamp, settings) -> dict:
    """Value send-outs and receipts of one month.

    mv         movements of the month (classified)
    avg_price  average price per valuation unit before subcontract flows
    orders     po, vendor, service (cut|finish), tariff_per_kg, service_uom, close_date
    """
    st = state.set_index("po").copy() if len(state) else empty_state().set_index("po")
    orders = orders.set_index("po")

    sent = mv[mv["source"] == "to_subcon"].copy()
    unit = sent["sku"].map(master["valuation_unit"])
    sent["val_qty"] = sent["qty"].where(unit == "unit", sent["kg"])
    sent["value"] = sent["val_qty"] * sent["sku"].map(avg_price).fillna(0.0)  # negative (out)
    for po, g in sent.groupby("po"):
        if po not in st.index:
            st.loc[po] = [0.0, 0.0, 0.0, False]
        st.loc[po, "sent_value"] += -g["value"].sum()
        st.loc[po, "sent_area"] += -g["area_m2"].sum()

    back = mv[mv["source"] == "from_subcon"].copy()
    back["base_value"] = 0.0
    back["tariff"] = 0.0
    expensed = 0.0
    for po, g in back.groupby("po"):
        if po not in st.index:
            raise ValueError(f"Receipt for subcontract order {po} that was never sent out")
        remaining = st.loc[po, "sent_value"] - st.loc[po, "returned_value"]
        share = g["area_m2"] / st.loc[po, "sent_area"] if st.loc[po, "sent_area"] else 0.0
        base = (st.loc[po, "sent_value"] * share).clip(lower=0.0)
        if base.sum() > remaining:  # never return more than was sent
            base = base * (remaining / base.sum()) if base.sum() else base
        back.loc[g.index, "base_value"] = base
        st.loc[po, "returned_value"] += base.sum()

    # close orders: leftover value goes to this month's receipts of the order
    for po in st.index:
        if st.loc[po, "closed"] or po not in orders.index:
            continue
        cd = orders.loc[po, "close_date"]
        if pd.isna(cd) or pd.Timestamp(cd) > month_end:
            continue
        left = st.loc[po, "sent_value"] - st.loc[po, "returned_value"]
        rows = back[back["po"] == po]
        if abs(left) > 0 and len(rows) and rows["area_m2"].sum() > 0:
            back.loc[rows.index, "base_value"] += left * rows["area_m2"] / rows["area_m2"].sum()
        else:
            expensed += left
        st.loc[po, "returned_value"] += left
        st.loc[po, "closed"] = True

    # processing tariff
    for i, r in back.iterrows():
        o = orders.loc[r["po"]]
        if o["service"] == "cut":
            rate = o["tariff_per_kg"] if pd.notna(o["tariff_per_kg"]) and o["tariff_per_kg"] > 0 \
                else settings.default_cut_tariff_per_kg
            back.loc[i, "tariff"] = rate * r["kg"]
        else:
            back.loc[i, "tariff"] = settings.service_tariff_per_uom.get(o["service_uom"], 0.0) * r["qty"]
    back["value"] = back["base_value"] + back["tariff"]

    st["outstanding"] = st["sent_value"] - st["returned_value"]
    return {
        "sent": sent,
        "back": back,
        "state": st.reset_index(),
        "expensed": expensed,
        "cut_tariff": back.loc[back["type"] == "rm", "tariff"].sum(),
        "service_tariff": back.loc[back["type"] == "fg", "tariff"].sum(),
    }
