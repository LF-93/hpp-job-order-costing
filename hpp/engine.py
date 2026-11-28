"""Monthly costing run: from stock movements to the periodic cost-of-goods report."""
from __future__ import annotations

from pathlib import Path

import pandas as pd

from . import checks, job_order, master as master_mod, overhead, purchases, stock_card, subcon
from .config import DEFAULT_SETTINGS, Settings

STOCK_COLS = ["sku", "qty", "kg", "value", "avg_price"]


def _val_qty(df, m):
    unit = df["sku"].map(m["valuation_unit"])
    return df["qty"].where(unit == "unit", df["kg"])


def _load_state(out_dir: Path, data_dir: Path, prev_month: str | None):
    if prev_month is None:
        stock = pd.read_csv(data_dir / "opening_stock.csv")
        stock["avg_price"] = 0.0
        sub = pd.read_csv(data_dir / "opening_subcon.csv") if (data_dir / "opening_subcon.csv").exists() \
            else subcon.empty_state()
        memos = pd.read_csv(data_dir / "opening_memos.csv") if (data_dir / "opening_memos.csv").exists() \
            else job_order.empty_state()
    else:
        sd = out_dir / "state" / prev_month
        stock, sub, memos = (pd.read_csv(sd / f) for f in ("stock.csv", "subcon.csv", "memos.csv"))
    memos = memos.reindex(columns=job_order.MEMO_COLS)
    memos["closed_month"] = memos["closed_month"].fillna("").astype(str)
    if len(sub):
        sub["closed"] = sub["closed"].astype(str).str.lower().isin(["true", "1"])
    return stock[STOCK_COLS] if "avg_price" in stock else stock, sub[subcon.STATE_COLS], memos


def run_month(data_dir, month: str, out_dir, prev_month: str | None = None,
              settings: Settings = DEFAULT_SETTINGS) -> dict:
    data_dir, out_dir = Path(data_dir), Path(out_dir)
    md = data_dir / month
    month_end = pd.Period(month, "M").end_time.normalize()

    m = master_mod.load_master(data_dir / "item_master.csv")
    spk = pd.read_csv(data_dir / "spk_listing.csv", dtype=str)
    spk["qty_ordered"] = spk["qty_ordered"].astype(float)
    orders = pd.read_csv(data_dir / "subcon_orders.csv", parse_dates=["close_date"])
    rates = purchases.load_tax_rates(data_dir / "tax_rates.csv")

    stock, sub_state, memo_state = _load_state(out_dir, data_dir, prev_month)
    stock = stock.copy()
    stock["val_qty"] = _val_qty(stock, m)
    open_stock = stock.copy()

    mv = stock_card.load_movements(md / "stock_movements.csv", m)
    mv = job_order.attach_memo(mv, spk)
    mv["val_qty"] = _val_qty(mv, m)
    receipts = purchases.value_receipts(md / "purchases.csv", rates)
    rec = purchases.receipts_by_sku(receipts)

    # --- A. average price after purchases ----------------------------------
    base = stock.set_index("sku")[["val_qty", "value", "avg_price"]]
    pur_qty = mv[mv["source"] == "purchase"].groupby("sku")["val_qty"].sum()
    avail = pd.DataFrame(index=sorted(set(base.index) | set(mv["sku"]) | set(rec.index)))
    avail["qty0"] = base["val_qty"].reindex(avail.index).fillna(0) + pur_qty.reindex(avail.index).fillna(0)
    avail["value0"] = base["value"].reindex(avail.index).fillna(0) + rec["value"].reindex(avail.index).fillna(0)
    last = base["avg_price"].reindex(avail.index).fillna(0)
    avail["avg0"] = (avail["value0"] / avail["qty0"]).where(avail["qty0"] > 0, last)

    # --- B. subcontract -----------------------------------------------------
    sc = subcon.process(mv, avail["avg0"], m, orders, sub_state, month_end, settings)
    sent_val = sc["sent"].groupby("sku")["value"].sum()
    sent_qty = sc["sent"].groupby("sku")["val_qty"].sum()
    back_rm = sc["back"][sc["back"]["type"] == "rm"]
    back_val = back_rm.groupby("sku")["value"].sum()
    back_qty = _val_qty(back_rm, m).groupby(back_rm["sku"]).sum() if len(back_rm) else pd.Series(dtype=float)
    ix = avail.index
    avail["qty1"] = avail["qty0"] + sent_qty.reindex(ix).fillna(0) + back_qty.reindex(ix).fillna(0)
    avail["value1"] = avail["value0"] + sent_val.reindex(ix).fillna(0) + back_val.reindex(ix).fillna(0)
    avail["avg1"] = (avail["value1"] / avail["qty1"]).where(avail["qty1"] > 0, avail["avg0"])

    # --- C. value raw-material and consumable outflows ----------------------
    is_raw = mv["type"].isin(["rm", "sp"])
    raw_out = mv[is_raw & ~mv["source"].isin(["purchase", "to_subcon", "from_subcon"])].copy()
    raw_out["value"] = raw_out["val_qty"] * raw_out["sku"].map(avail["avg1"])
    mv["value"] = 0.0
    mv.loc[raw_out.index, "value"] = raw_out["value"]

    # --- D. job orders ------------------------------------------------------
    jo = job_order.run(mv, spk, memo_state, m, month, month_end, settings.wip_close_threshold)

    # --- E. overhead --------------------------------------------------------
    oh = overhead.overhead_pool(md / "trial_balance.csv", sc["cut_tariff"] + sc["service_tariff"], settings)
    consumables = mv[mv["source"].isin(["issue_consumable", "return_consumable"])]
    printed_memos = set(spk.loc[spk["spk"].str.upper().str.startswith("SPKFL"), "memo"])
    ab = overhead.absorb(jo["finished"], consumables, oh["pool"], printed_memos, m)
    fin = ab["finished"]

    # --- F. finished goods average price ------------------------------------
    back_fg = sc["back"][sc["back"]["type"] == "fg"]
    fg_in_val = pd.concat([fin.groupby("sku")["value"].sum(), back_fg.groupby("sku")["value"].sum()]).groupby(level=0).sum()
    fg_in_qty = pd.concat([fin.groupby("sku")["val_qty"].sum(), back_fg.groupby("sku")["val_qty"].sum()]).groupby(level=0).sum()
    is_fg = avail.index.map(m["type"]) == "fg"
    fgi = avail.index[is_fg]
    avail.loc[fgi, "qty1"] = avail.loc[fgi, "qty0"] + fg_in_qty.reindex(fgi).fillna(0)
    avail.loc[fgi, "value1"] = avail.loc[fgi, "value0"] + fg_in_val.reindex(fgi).fillna(0)
    avail.loc[fgi, "avg1"] = (avail.loc[fgi, "value1"] / avail.loc[fgi, "qty1"]).where(
        avail.loc[fgi, "qty1"] > 0, avail.loc[fgi, "avg0"])
    fg_out = mv[(mv["type"] == "fg") & ~mv["source"].isin(["finished_goods", "from_subcon", "purchase"])].copy()
    fg_out["value"] = fg_out["val_qty"] * fg_out["sku"].map(avail["avg1"])
    mv.loc[fg_out.index, "value"] = fg_out["value"]

    # --- G. closing stock per SKU ------------------------------------------
    close = stock_card.closing_quantities(open_stock[["sku", "qty", "kg"]], mv[mv["type"] != "wip"])
    close = close[close["sku"].map(m["type"]).fillna("?") != "wip"]
    close["val_qty"] = _val_qty(close, m)
    close["avg_price"] = close["sku"].map(avail["avg1"]).fillna(0.0)
    close["value"] = close["val_qty"] * close["avg_price"]
    close["type"] = close["sku"].map(m["type"])

    # --- H. periodic report and control ------------------------------------
    rep = _periodic(open_stock, close, sub_state, sc, memo_state, jo, oh, ab, mv, receipts, m)

    # --- I. checks and save -------------------------------------------------
    chk = checks.run_all(mv, close, receipts, jo, m)
    sd = out_dir / "state" / month
    sd.mkdir(parents=True, exist_ok=True)
    close[STOCK_COLS].to_csv(sd / "stock.csv", index=False)
    sc["state"][subcon.STATE_COLS].to_csv(sd / "subcon.csv", index=False)
    jo["state"][job_order.MEMO_COLS].to_csv(sd / "memos.csv", index=False)

    result = {"month": month, "report": rep, "stock": close, "finished": fin, "memos": jo["state"],
              "closings": jo["closings"], "review": jo["review"], "subcon": sc["state"],
              "rates": ab["rates"], "checks": chk, "overhead": oh}
    from .report import write_excel
    write_excel(result, out_dir / f"hpp_report_{month}.xlsx")
    return result


def _periodic(open_stock, close, sub_open, sc, memo_open, jo, oh, ab, mv, receipts, m):
    t_open = open_stock["sku"].map(m["type"])
    open_raw = open_stock.loc[t_open.isin(["rm", "sp"]), "value"].sum()
    open_fg = open_stock.loc[t_open == "fg", "value"].sum()
    open_sub = (sub_open["sent_value"] - sub_open["returned_value"]).sum() if len(sub_open) else 0.0
    mo = memo_open.copy()
    num = ["printing_material", "slitting_material", "support_material", "booked_value"]
    mo[num] = mo[num].astype(float)
    open_wip = (mo["printing_material"] + mo["slitting_material"] + mo["support_material"]
                - mo["booked_value"]).where(mo["closed_month"] == "", 0.0).sum() if len(mo) else 0.0

    end_raw = close.loc[close["type"].isin(["rm", "sp"]), "value"].sum()
    end_fg = close.loc[close["type"] == "fg", "value"].sum()
    end_sub = sc["state"]["outstanding"].sum()
    end_wip = jo["state"]["wip"].sum()

    rtype = receipts["sku"].map(m["type"])
    pret = mv[mv["source"] == "purchase_return"]
    purch_raw = receipts.loc[rtype.isin(["rm", "sp"]), "value"].sum() + pret.loc[pret["type"].isin(["rm", "sp"]), "value"].sum()
    purch_fg = receipts.loc[rtype == "fg", "value"].sum() + pret.loc[pret["type"] == "fg", "value"].sum()
    sales_raw = -mv.loc[(mv["source"] == "sales") & mv["type"].isin(["rm", "sp"]), "value"].sum()

    adj = mv[mv["source"] == "adjustment"]
    adj_raw = adj.loc[adj["type"].isin(["rm", "sp"]), "value"].sum()
    adj_fg = adj.loc[adj["type"] == "fg", "value"].sum()
    sales_fg = -mv.loc[(mv["source"] == "sales") & (mv["type"] == "fg"), "value"].sum()
    returns_fg = mv.loc[(mv["source"] == "sales_return") & (mv["type"] == "fg"), "value"].sum()

    material_used = (open_raw + open_sub + open_wip) + purch_raw + sc["cut_tariff"] + adj_raw \
        - (end_raw + end_sub + end_wip) - sales_raw
    fg_available = open_fg + purch_fg + material_used + oh["pool"] + sc["service_tariff"] + returns_fg + adj_fg
    cogs_periodic = fg_available - end_fg + sales_raw

    fin = ab["finished"]
    booked_material = fin["material_value"].sum()
    back_fg_base = sc["back"].loc[sc["back"]["type"] == "fg", "base_value"].sum()
    consumables_absorbed = fin["consumables"].sum()
    variance = material_used - (booked_material + consumables_absorbed + back_fg_base)
    expensed = jo["expensed"] + sc["expensed"] + ab["unabsorbed"]
    cogs_perpetual = sales_fg + sales_raw + expensed

    open_total = open_raw + open_sub + open_wip + open_fg
    end_total_sku = end_raw + end_sub + end_wip + end_fg
    end_total_flow = open_total + purch_raw + purch_fg + oh["tb_total"] + adj_raw + adj_fg + returns_fg - cogs_perpetual
    lines = [
        ("Opening stock - raw & supporting material", open_raw),
        ("Opening material at subcontractors", open_sub),
        ("Opening work in progress", open_wip),
        ("Purchases - raw & supporting material", purch_raw),
        ("Subcontract cutting cost (at tariff)", sc["cut_tariff"]),
        ("Stock adjustment - material", adj_raw),
        ("Closing stock - raw & supporting material", -end_raw),
        ("Closing material at subcontractors", -end_sub),
        ("Closing work in progress", -end_wip),
        ("Material sold (at cost)", -sales_raw),
        ("MATERIAL USED", material_used),
        ("Opening stock - finished goods", open_fg),
        ("Purchases - finished goods", purch_fg),
        ("Factory overhead (trial balance less subcontract)", oh["pool"]),
        ("Subcontract finishing service (at tariff)", sc["service_tariff"]),
        ("Sales returns", returns_fg),
        ("Stock adjustment - finished goods", adj_fg),
        ("GOODS AVAILABLE FOR SALE", fg_available),
        ("Closing stock - finished goods", -end_fg),
        ("Material sold (at cost)", sales_raw),
        ("COST OF GOODS SOLD (periodic)", cogs_periodic),
        ("", None),
        ("Cost of goods sold - perpetual (sales x average cost + expensed items)", cogs_perpetual),
        ("   of which expensed: closed-memo leftovers, unabsorbed overhead, subcontract leftovers", expensed),
        ("Material booked to finished goods (incl. WIP closing)", booked_material),
        ("VARIANCE: material used - booked material - consumables - subcontract finished goods", variance),
        ("", None),
        ("Trial balance overhead (total)", oh["tb_total"]),
        ("   subcontract account (cash basis, control only)", oh["subcon_cash"]),
        ("   subcontract cost charged at tariff", sc["cut_tariff"] + sc["service_tariff"]),
        ("Closing total stock - by flow", end_total_flow),
        ("Closing total stock - by item", end_total_sku),
        ("CONTROL (must be 0)", end_total_flow - end_total_sku),
    ]
    return pd.DataFrame(lines, columns=["line", "amount"])


def run(data_dir, months: list[str], out_dir, settings: Settings = DEFAULT_SETTINGS) -> list[dict]:
    """Run several months in order; each month starts from the previous month's closing state."""
    results, prev = [], None
    for mth in months:
        results.append(run_month(data_dir, mth, out_dir, prev, settings))
        prev = mth
    return results
