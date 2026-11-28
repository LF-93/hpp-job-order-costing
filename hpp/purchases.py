"""Purchase receipts: convert to local currency at the tax exchange rate and add landed cost."""
from __future__ import annotations

import pandas as pd


def load_tax_rates(path) -> pd.DataFrame:
    """Weekly tax exchange rates: currency, valid_from, valid_to, rate."""
    r = pd.read_csv(path, parse_dates=["valid_from", "valid_to"])
    r["currency"] = r["currency"].str.upper()
    return r


def rate_for(rates: pd.DataFrame, currency: str, date) -> float:
    currency = str(currency).upper()
    if currency in ("IDR", "LOCAL", ""):
        return 1.0
    hit = rates[(rates["currency"] == currency) & (rates["valid_from"] <= date) & (rates["valid_to"] >= date)]
    if hit.empty:
        raise ValueError(f"No tax rate for {currency} on {date:%Y-%m-%d}")
    return float(hit["rate"].iloc[0])


def value_receipts(path, rates: pd.DataFrame) -> pd.DataFrame:
    """Value every receipt line: amount x rate + freight + import cost (all landed cost)."""
    p = pd.read_csv(path, parse_dates=["date"])
    cache: dict = {}
    def _rate(row):
        key = (row["currency"], row["date"])
        if key not in cache:  # one lookup per (currency, date)
            cache[key] = rate_for(rates, row["currency"], row["date"])
        return cache[key]
    p["rate"] = p.apply(_rate, axis=1)
    p["value"] = p["amount"] * p["rate"] + p["freight"].fillna(0) + p["import_cost"].fillna(0)
    return p


def receipts_by_sku(receipts: pd.DataFrame) -> pd.DataFrame:
    return receipts.groupby("sku")[["qty", "kg", "value"]].sum()
