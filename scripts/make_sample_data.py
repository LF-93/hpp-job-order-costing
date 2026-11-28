"""Create the fictional sample data set (3 months) used by the demo and the tests.

All items, prices, vendors, accounts and quantities are invented for
"PT Contoh Label", a made-up label and thermal-roll converter.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[1] / "data" / "sample"

MASTER = [
    # sku, description, type, uom, valuation_unit, remark, length_m, width_mm, gsm, kg_per_unit
    ("JB-TH55-1090", "Jumbo thermal 55 gsm 1090 mm", "rm", "roll", "unit", "thermal", 6000, 1090, 55, 359.7),
    ("JB-TH55-545", "Jumbo thermal 55 gsm 545 mm (cut)", "rm", "roll", "unit", "thermal", 6000, 545, 55, 179.85),
    ("JB-TL80-1000", "Jumbo thermal label 80 gsm 1000 mm", "rm", "roll", "unit", "thermal label", 3000, 1000, 80, 240.0),
    ("JB-HV70-REM", "Remnant jumbo HVS 70 gsm", "rm", "kg", "kg", "hvs", 0, 0, 70, 1.0),
    ("CORE-12", "Paper core 12 mm", "sp", "pcs", "unit", "core", 0, 0, 0, 0.0),
    ("BOX-100", "Carton box (100 rolls)", "sp", "pcs", "unit", "carton", 0, 0, 0, 0.0),
    ("INK-FLX-BLK", "Flexo ink black", "sp", "kg", "kg", "ink", 0, 0, 0, 1.0),
    ("TAPE-PCK", "Packing tape", "sp", "roll", "unit", "", 0, 0, 0, 0.0),
    ("PJ-TL80-1000", "Printed jumbo label 1000 mm", "wip", "roll", "unit", "thermal label", 3000, 1000, 80, 240.0),
    ("RL-TH57-40", "Thermal roll 57 mm x 40 m", "fg", "roll", "unit", "thermal roll", 40, 57, 55, 0.1254),
    ("RL-TH80-60", "Thermal roll 80 mm x 60 m", "fg", "roll", "unit", "thermal roll", 60, 80, 55, 0.264),
    ("LB-TL100-50", "Printed label roll 100 mm x 50 m", "fg", "roll", "unit", "label", 50, 100, 80, 0.4),
]
KG = {r[0]: r[9] for r in MASTER}

OPENING = [  # sku, qty, kg, value
    ("JB-TH55-1090", 8, 8 * 359.7, 8 * 4_300_000),
    ("JB-TL80-1000", 4, 4 * 240.0, 4 * 3_900_000),
    ("JB-HV70-REM", 0, 300, 300 * 14_000),
    ("CORE-12", 20_000, 0, 20_000 * 250),
    ("BOX-100", 1_500, 0, 1_500 * 4_000),
    ("INK-FLX-BLK", 0, 50, 50 * 120_000),
    ("TAPE-PCK", 300, 0, 300 * 9_000),
    ("RL-TH57-40", 5_000, 5_000 * 0.1254, 5_000 * 2_100),
    ("RL-TH80-60", 2_000, 2_000 * 0.264, 2_000 * 3_800),
    ("LB-TL100-50", 500, 500 * 0.4, 500 * 9_500),
]

# a December job order still open at the start of the year
OPENING_MEMOS = [dict(memo="M-2512-07", printing_material=0, slitting_material=4_300_000, support_material=300_000,
                      printed_in_kg=0, printed_out_kg=0, finished_qty=2_830, booked_value=4_540_000,
                      booked_qty=2_830, closed_month="")]

SPK = [  # spk, memo, finished_sku, qty_ordered, status, close_date
    ("SPKSL/2512/07", "M-2512-07", "RL-TH57-40", 2_850, "C", "2026-01-08"),
    ("SPKSL/2601/01", "M-2601-01", "RL-TH57-40", 11_000, "C", "2026-02-20"),
    ("SPKFL/2601/02", "M-2601-02", "LB-TL100-50", 1_180, "C", "2026-01-31"),
    ("SPKSL/2601/02", "M-2601-02", "LB-TL100-50", 1_180, "C", "2026-02-25"),
    ("SPKSL/2601/03", "M-2601-03", "RL-TH80-60", 2_600, "C", "2026-03-20"),
    ("SPKSL/2602/04", "M-2602-04", "RL-TH57-40", 2_700, "C", "2026-03-25"),
    ("SPKFL/2603/05", "M-2603-05", "LB-TL100-50", 600, "O", ""),
    ("SPKSL/2603/05", "M-2603-05", "LB-TL100-50", 600, "O", ""),
    ("SPKSL/2603/06", "M-2603-06", "RL-TH57-40", 5_700, "O", ""),
]

SUBCON_ORDERS = [  # po, vendor, service, tariff_per_kg, service_uom, close_date
    ("PO-SC-2601", "Subcon A (cutting)", "cut", 600, "", "2026-02-28"),
    ("PO-SV-2603", "Subcon B (finishing)", "finish", None, "roll", "2026-03-31"),
]

TAX_RATES = [("USD", f"2026-{m:02d}-{d0:02d}", f"2026-{m:02d}-{d1:02d}", r)
             for m, rs in [(1, [16210, 16255, 16240, 16290]), (2, [16310, 16280, 16335, 16360]),
                           (3, [16340, 16395, 16410, 16380])]
             for (d0, d1), r in zip([(1, 7), (8, 14), (15, 21), (22, 31 if m != 2 else 28)], rs)]


def mv(date, form, sku, qty, kg=None, spk="", po=""):
    return dict(date=date, form_no=form, sku=sku, qty=qty, kg=qty * KG[sku] if kg is None else kg, spk=spk, po=po)


def buy(date, form, sku, qty, kg, currency, amount, freight=0, import_cost=0):
    return dict(form_no=form, date=date, sku=sku, qty=qty, kg=kg, currency=currency, amount=amount,
                freight=freight, import_cost=import_cost)


def month_jan():
    p = [buy("2026-01-05", "BPB-2601-001", "JB-TH55-1090", 10, 3597, "IDR", 44_000_000, 500_000),
         buy("2026-01-09", "BPB-2601-002", "JB-TL80-1000", 6, 1440, "USD", 1_500, 0, 600_000),
         buy("2026-01-12", "BPB-2601-003", "CORE-12", 30_000, 0, "IDR", 7_200_000),
         buy("2026-01-12", "BPB-2601-004", "BOX-100", 2_000, 0, "IDR", 7_800_000),
         buy("2026-01-15", "BPB-2601-005", "INK-FLX-BLK", 0, 40, "IDR", 4_800_000)]
    m = [mv(r["date"], r["form_no"], r["sku"], r["qty"], r["kg"]) for r in p]
    m += [
        mv("2026-01-06", "BPBB-SL-2601-001", "JB-TH55-1090", -4, spk="SPKSL/2601/01"),
        mv("2026-01-06", "BPBP-SL-2601-001", "CORE-12", -8_600, spk="SPKSL/2601/01"),
        mv("2026-01-06", "BPBP-SL-2601-002", "BOX-100", -86, spk="SPKSL/2601/01"),
        mv("2026-01-20", "BSTBJ-2601-001", "RL-TH57-40", 8_550, spk="SPKSL/2601/01"),
        mv("2026-01-10", "BPBB-FL-2601-003", "JB-TL80-1000", -2, spk="SPKFL/2601/02"),
        mv("2026-01-10", "BPOP-FL-2601-001", "INK-FLX-BLK", 0, kg=-12),
        mv("2026-01-18", "BSTHP-2601-001", "PJ-TL80-1000", 2, kg=470, spk="SPKFL/2601/02"),
        mv("2026-01-14", "BPBB-SL-2601-004", "JB-TH55-1090", -2, spk="SPKSL/2601/03"),
        mv("2026-01-14", "BPBP-SL-2601-005", "CORE-12", -1_300, spk="SPKSL/2601/03"),
        mv("2026-01-14", "BPBP-SL-2601-006", "BOX-100", -13, spk="SPKSL/2601/03"),
        mv("2026-01-25", "BSTBJ-2601-002", "RL-TH80-60", 1_300, spk="SPKSL/2601/03"),
        mv("2026-01-08", "BPOP-SL-2601-002", "TAPE-PCK", -40),
        mv("2026-01-16", "SJ-MO-2601-001", "JB-TH55-1090", -2, po="PO-SC-2601"),
        mv("2026-01-28", "MH-2601-001", "JB-TH55-545", 2, po="PO-SC-2601"),
        mv("2026-01-22", "SJ-2601-001", "RL-TH57-40", -9_000),
        mv("2026-01-23", "SJ-2601-002", "RL-TH80-60", -1_500),
        mv("2026-01-24", "SJ-2601-003", "LB-TL100-50", -400),
        mv("2026-01-27", "SJ/RT/2601/001", "RL-TH80-60", 20),
        mv("2026-01-31", "ADJ-2601-001", "BOX-100", -5),
    ]
    tb = [("OH-01", "Electricity", 1_450_000, 0), ("OH-02", "Factory wages", 2_200_000, 0),
          ("OH-03", "Depreciation - machines", 900_000, 0), ("OH-04", "Subcontract cutting (cash)", 150_000, 0),
          ("OH-05", "Maintenance", 300_000, 0), ("OH-06", "Purchase discount", 0, 50_000)]
    return p, m, tb


def month_feb():
    p = [buy("2026-02-04", "BPB-2602-001", "JB-TH55-1090", 8, 2877.6, "IDR", 35_600_000, 400_000),
         buy("2026-02-11", "BPB-2602-002", "JB-TL80-1000", 4, 960, "USD", 1_000, 0, 450_000),
         buy("2026-02-11", "BPB-2602-003", "TAPE-PCK", 200, 0, "IDR", 1_800_000)]
    m = [mv(r["date"], r["form_no"], r["sku"], r["qty"], r["kg"]) for r in p]
    m += [
        mv("2026-02-03", "BPBP-SL-2602-001", "CORE-12", -2_800, spk="SPKSL/2601/01"),
        mv("2026-02-03", "BPBP-SL-2602-002", "BOX-100", -28, spk="SPKSL/2601/01"),
        mv("2026-02-10", "BSTBJ-2602-001", "RL-TH57-40", 2_850, spk="SPKSL/2601/01"),
        mv("2026-02-05", "BPHP-2602-001", "PJ-TL80-1000", -2, kg=-470, spk="SPKSL/2601/02"),
        mv("2026-02-05", "BPBP-SL-2602-003", "CORE-12", -1_170, spk="SPKSL/2601/02"),
        mv("2026-02-05", "BPBP-SL-2602-004", "BOX-100", -12, spk="SPKSL/2601/02"),
        mv("2026-02-19", "BSTBJ-2602-002", "LB-TL100-50", 1_170, spk="SPKSL/2601/02"),
        mv("2026-02-12", "MH-2602-001", "JB-TH55-545", 1, po="PO-SC-2601"),
        mv("2026-02-14", "BPBB-SL-2602-005", "JB-TH55-545", -2, spk="SPKSL/2602/04"),
        mv("2026-02-14", "BPBP-SL-2602-006", "CORE-12", -1_350, spk="SPKSL/2602/04"),
        mv("2026-02-14", "BPBP-SL-2602-007", "BOX-100", -14, spk="SPKSL/2602/04"),
        mv("2026-02-24", "BSTBJ-2602-003", "RL-TH57-40", 1_350, spk="SPKSL/2602/04"),
        mv("2026-02-06", "BPOP-SL-2602-001", "TAPE-PCK", -30),
        mv("2026-02-20", "SJ-2602-001", "RL-TH57-40", -3_500),
        mv("2026-02-21", "SJ-2602-002", "LB-TL100-50", -900),
        mv("2026-02-22", "SJ-2602-003", "RL-TH80-60", -600),
    ]
    tb = [("OH-01", "Electricity", 1_380_000, 0), ("OH-02", "Factory wages", 2_200_000, 0),
          ("OH-03", "Depreciation - machines", 900_000, 0), ("OH-04", "Subcontract cutting (cash)", 280_000, 0),
          ("OH-05", "Maintenance", 250_000, 0)]
    return p, m, tb


def month_mar():
    p = [buy("2026-03-03", "BPB-2603-001", "CORE-12", 10_000, 0, "IDR", 2_450_000),
         buy("2026-03-09", "BPB-2603-002", "JB-TH55-1090", 5, 1798.5, "IDR", 22_400_000, 250_000)]
    m = [mv(r["date"], r["form_no"], r["sku"], r["qty"], r["kg"]) for r in p]
    m += [
        mv("2026-03-04", "BPBP-SL-2603-001", "CORE-12", -1_250, spk="SPKSL/2601/03"),
        mv("2026-03-04", "BPBP-SL-2603-002", "BOX-100", -13, spk="SPKSL/2601/03"),
        mv("2026-03-12", "BSTBJ-2603-001", "RL-TH80-60", 1_250, spk="SPKSL/2601/03"),
        mv("2026-03-06", "BPBP-SL-2603-003", "CORE-12", -1_280, spk="SPKSL/2602/04"),
        mv("2026-03-06", "BPBP-SL-2603-004", "BOX-100", -13, spk="SPKSL/2602/04"),
        mv("2026-03-15", "BSTBJ-2603-002", "RL-TH57-40", 1_280, spk="SPKSL/2602/04"),
        mv("2026-03-17", "BPBB-FL-2603-005", "JB-TL80-1000", -1, spk="SPKFL/2603/05"),
        mv("2026-03-17", "BPOP-FL-2603-001", "INK-FLX-BLK", 0, kg=-6),
        mv("2026-03-26", "BSTHP-2603-001", "PJ-TL80-1000", 1, kg=235, spk="SPKFL/2603/05"),
        mv("2026-03-11", "BPBB-SL-2603-006", "JB-TH55-1090", -2, spk="SPKSL/2603/06"),
        mv("2026-03-11", "BPBP-SL-2603-007", "CORE-12", -5_700, spk="SPKSL/2603/06"),
        mv("2026-03-11", "BPBP-SL-2603-008", "BOX-100", -57, spk="SPKSL/2603/06"),
        mv("2026-03-19", "BSTBJ-2603-003", "RL-TH57-40", 5_700, spk="SPKSL/2603/06"),
        mv("2026-03-05", "BPOP-SL-2603-001", "TAPE-PCK", -30),
        mv("2026-03-10", "SJ-MO-2603-001", "JB-TH55-545", -1, po="PO-SV-2603"),
        mv("2026-03-27", "MH-2603-001", "RL-TH57-40", 1_320, po="PO-SV-2603"),
        mv("2026-03-20", "SJ-2603-001", "RL-TH57-40", -7_500),
        mv("2026-03-21", "SJ-2603-002", "RL-TH80-60", -1_200),
        mv("2026-03-22", "SJ-2603-003", "LB-TL100-50", -300),
        mv("2026-03-23", "SJ-2603-004", "JB-HV70-REM", 0, kg=-100),
        mv("2026-03-24", "RT-2603-001", "BOX-100", -50),
    ]
    tb = [("OH-01", "Electricity", 1_150_000, 0), ("OH-02", "Factory wages", 2_250_000, 0),
          ("OH-03", "Depreciation - machines", 900_000, 0), ("OH-04", "Subcontract cutting (cash)", 0, 0),
          ("OH-05", "Maintenance", 420_000, 0), ("OH-06", "Purchase discount", 0, 30_000)]
    return p, m, tb


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(MASTER, columns=["sku", "description", "type", "uom", "valuation_unit", "remark",
                                  "length_m", "width_mm", "gsm", "kg_per_unit"]).to_csv(OUT / "item_master.csv", index=False)
    pd.DataFrame(OPENING, columns=["sku", "qty", "kg", "value"]).to_csv(OUT / "opening_stock.csv", index=False)
    pd.DataFrame(OPENING_MEMOS).to_csv(OUT / "opening_memos.csv", index=False)
    pd.DataFrame(SPK, columns=["spk", "memo", "finished_sku", "qty_ordered", "status", "close_date"]) \
        .to_csv(OUT / "spk_listing.csv", index=False)
    pd.DataFrame(SUBCON_ORDERS, columns=["po", "vendor", "service", "tariff_per_kg", "service_uom", "close_date"]) \
        .to_csv(OUT / "subcon_orders.csv", index=False)
    pd.DataFrame(TAX_RATES, columns=["currency", "valid_from", "valid_to", "rate"]).to_csv(OUT / "tax_rates.csv", index=False)
    for month, fn in [("2026-01", month_jan), ("2026-02", month_feb), ("2026-03", month_mar)]:
        d = OUT / month
        d.mkdir(exist_ok=True)
        p, m, tb = fn()
        pd.DataFrame(p).to_csv(d / "purchases.csv", index=False)
        pd.DataFrame(m).sort_values(["date", "form_no"]).to_csv(d / "stock_movements.csv", index=False)
        pd.DataFrame(tb, columns=["account", "name", "debit", "credit"]).to_csv(d / "trial_balance.csv", index=False)
    print(f"Sample data written to {OUT}")


if __name__ == "__main__":
    main()
