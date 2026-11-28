"""Job-order costing per memo (one memo = one customer order, one or more SPKs).

A memo may run through two stages:
  printing (SPKFL): plain jumbo -> printed jumbo (BSTHP)
  slitting (SPKSL): printed jumbo (BPHP) or plain jumbo -> finished rolls (BSTBJ)
Material is accumulated per memo since it opened. Each month the finished
rolls are valued at the memo's remaining cost per roll:

  cost per roll = (cost available for finishing - value already booked)
                  / (qty basis - qty already booked)
  qty basis     = max(qty ordered on the memo, qty actually finished)

so rolls booked in earlier months are never revalued. What is not yet booked
stays in work in progress (WIP). A memo whose SPKs are all closed and whose
leftover is below the threshold is closed into cost of goods.
"""
from __future__ import annotations

import pandas as pd

MEMO_COLS = ["memo", "printing_material", "slitting_material", "support_material",
             "printed_in_kg", "printed_out_kg", "finished_qty", "booked_value", "booked_qty",
             "closed_month"]


def empty_state() -> pd.DataFrame:
    return pd.DataFrame(columns=MEMO_COLS)


def attach_memo(mv: pd.DataFrame, spk: pd.DataFrame) -> pd.DataFrame:
    """Look up the memo of every production movement by its SPK number."""
    lookup = spk.set_index("spk")["memo"]
    mv = mv.copy()
    mv["memo"] = mv["spk"].map(lookup)
    mv.loc[(mv["spk"] != "") & mv["memo"].isna(), "memo"] = "UNASSIGNED"
    return mv


def run(mv: pd.DataFrame, spk: pd.DataFrame, state: pd.DataFrame, master: pd.DataFrame,
        month: str, month_end: pd.Timestamp, threshold: float) -> dict:
    st = state.set_index("memo").copy() if len(state) else empty_state().set_index("memo")
    num = [c for c in MEMO_COLS if c not in ("memo", "closed_month")]
    st[num] = st[num].astype(float)

    prod = mv[mv["memo"].notna()].copy()
    for memo in prod["memo"].unique():
        if memo not in st.index:
            st.loc[memo] = [0.0] * len(num) + [""]

    # 1. material taken this month (issues positive, returns negative)
    mat = prod[prod["source"].isin(["issue_material", "return_material"])].copy()
    mat["cost"] = -mat["value"]
    stage = pd.Series("support_material", index=mat.index)
    stage[(mat["type"] == "rm") & (mat["division"] == "printing")] = "printing_material"
    stage[(mat["type"] == "rm") & (mat["division"] != "printing")] = "slitting_material"
    mat["stage"] = stage
    for (memo, stg), v in mat.groupby(["memo", "stage"])["cost"].sum().items():
        st.loc[memo, stg] += v

    # 2. printed jumbo in/out (kg)
    for memo, v in prod[prod["source"] == "printed_in"].groupby("memo")["kg"].sum().items():
        st.loc[memo, "printed_in_kg"] += v
    for memo, v in prod[prod["source"] == "printed_out"].groupby("memo")["kg"].sum().items():
        st.loc[memo, "printed_out_kg"] += -v

    # 3. value of printed jumbo: all printing material, once printed jumbo exists
    st["printed_value"] = st["printing_material"].where(st["printed_in_kg"] > 0, 0.0)
    taken = (st["printed_out_kg"] / st["printed_in_kg"]).where(st["printed_in_kg"] > 0, 0.0).clip(upper=1.0)
    st["printed_taken_value"] = st["printed_value"] * taken
    st["available"] = st["printed_taken_value"] + st["slitting_material"] + st["support_material"]
    st["total_material"] = st["printing_material"] + st["slitting_material"] + st["support_material"]

    # 4. value finished rolls of this month
    fg = prod[prod["source"] == "finished_goods"].copy()
    for memo, v in fg.groupby("memo")["qty"].sum().items():
        st.loc[memo, "finished_qty"] += v
    ordered = spk[spk["spk"].str.upper().str.startswith("SPKSL")].groupby("memo")["qty_ordered"].sum()
    st["qty_basis"] = pd.concat([st["finished_qty"], st.index.to_series().map(ordered).fillna(0.0)], axis=1).max(axis=1)
    denom = st["qty_basis"] - st["booked_qty"]
    st["cost_per_unit"] = ((st["available"] - st["booked_value"]) / denom).where(denom > 0, 0.0)
    fg["material_value"] = fg["qty"] * fg["memo"].map(st["cost_per_unit"])
    fg["closing_add"] = 0.0
    for memo, g in fg.groupby("memo"):
        st.loc[memo, "booked_value"] += g["material_value"].sum()
        st.loc[memo, "booked_qty"] += g["qty"].sum()

    # 5. close finished memos
    spk2 = spk.copy()
    spk2["close_date"] = pd.to_datetime(spk2["close_date"])
    status = spk2.groupby("memo").apply(
        lambda g: bool((g["status"].str.upper() == "C").all() and (g["close_date"] <= month_end).all()),
        include_groups=False)
    closings, review, expensed = [], [], 0.0
    for memo in st.index:
        if st.loc[memo, "closed_month"] or not status.get(memo, False):
            continue
        total = st.loc[memo, "total_material"]
        left = total - st.loc[memo, "booked_value"]
        share = left / total if total else 0.0
        row = {"memo": memo, "material": total, "booked": st.loc[memo, "booked_value"],
               "leftover": left, "leftover_pct": share}
        if abs(share) < threshold:
            rows = fg[fg["memo"] == memo]
            if len(rows):
                fg.loc[rows.index, "closing_add"] = left * rows["qty"] / rows["qty"].sum()
                row["treatment"] = "added to this month's finished goods"
            else:
                expensed += left
                row["treatment"] = "expensed to cost of goods sold"
            st.loc[memo, "booked_value"] += left
            st.loc[memo, "closed_month"] = month
            closings.append(row)
        else:
            row["treatment"] = "kept in WIP - review"
            review.append(row)

    fg["material_value"] += fg["closing_add"]
    st["wip"] = (st["total_material"] - st["booked_value"]).where(st["closed_month"] == "", 0.0)
    st.loc[st["closed_month"] != "", "wip"] = 0.0
    st["printing_wip"] = (st["printing_material"] - st["printed_value"]).where(st["closed_month"] == "", 0.0)
    st["printed_jumbo_wip"] = (st["printed_value"] - st["printed_taken_value"]).where(st["closed_month"] == "", 0.0)

    return {
        "finished": fg,
        "state": st.reset_index(),
        "closings": pd.DataFrame(closings),
        "review": pd.DataFrame(review),
        "expensed": expensed,
    }
