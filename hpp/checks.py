"""Data-quality checks produced with every run. Each returns a table of exceptions."""
from __future__ import annotations

import pandas as pd


def run_all(mv: pd.DataFrame, close: pd.DataFrame, receipts: pd.DataFrame, jo: dict, master) -> dict:
    out = {}

    out["Unknown form type"] = mv.loc[mv["source"] == "unknown", ["date", "form_no", "sku", "qty", "kg"]]
    out["SKU not in master"] = mv.loc[~mv["sku"].isin(master.index), ["date", "form_no", "sku"]]
    prod_src = ["issue_material", "return_material", "printed_in", "printed_out", "finished_goods"]
    out["Production form without SPK"] = mv.loc[mv["source"].isin(prod_src) & (mv["spk"] == ""),
                                                ["date", "form_no", "sku", "qty", "kg"]]
    out["SPK not in listing"] = mv.loc[mv["memo"] == "UNASSIGNED", ["date", "form_no", "spk", "sku", "qty"]]
    out["Negative closing stock"] = close.loc[(close["qty"] < -1e-9) | (close["kg"] < -1e-6), ["sku", "qty", "kg"]]
    out["Stock without price"] = close.loc[(close["qty"].abs() > 1e-9) & (close["avg_price"] == 0), ["sku", "qty", "kg"]]

    # receipts in the stock card vs priced receipts
    a = mv[mv["source"] == "purchase"].groupby("sku")["qty"].sum()
    b = receipts.groupby("sku")["qty"].sum()
    diff = pd.concat([a.rename("stock_card_qty"), b.rename("receipt_qty")], axis=1).fillna(0)
    diff["difference"] = diff["stock_card_qty"] - diff["receipt_qty"]
    out["Receipt qty mismatch"] = diff[diff["difference"].abs() > 1e-9].reset_index(names="sku")

    # printed jumbo: kg taken by slitting should match kg produced by printing (cumulative)
    st = jo["state"]
    pj = st[["memo", "printed_in_kg", "printed_out_kg"]].copy()
    pj["difference_kg"] = pj["printed_in_kg"] - pj["printed_out_kg"]
    # only once slitting has started taking printed jumbo for the memo
    out["Printed jumbo in vs out (kg)"] = pj[(pj["printed_out_kg"] > 0) & (pj["difference_kg"].abs() > 0.5)]

    out["Closed memo kept in WIP (review)"] = jo["review"]
    return out


def summary(checks: dict) -> pd.DataFrame:
    return pd.DataFrame([(k, len(v), "OK" if len(v) == 0 else "CHECK") for k, v in checks.items()],
                        columns=["check", "rows", "status"])
