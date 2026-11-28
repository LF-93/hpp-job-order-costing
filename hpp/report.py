"""Write one Excel workbook per month."""
from __future__ import annotations

from pathlib import Path

import pandas as pd
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter

from .checks import summary

HEADER = PatternFill("solid", fgColor="1F3A5F")


def _format(ws, money_cols=()):
    for c in ws[1]:
        c.font = Font(bold=True, color="FFFFFF")
        c.fill = HEADER
    for i, col in enumerate(ws.iter_cols(min_row=1, max_row=min(ws.max_row, 200)), start=1):
        width = max(len(str(c.value)) if c.value is not None else 0 for c in col)
        ws.column_dimensions[get_column_letter(i)].width = min(max(10, width + 2), 70)
        if ws.cell(1, i).value in money_cols or any(k in str(ws.cell(1, i).value) for k in ("value", "amount", "material", "overhead", "price", "cost")):
            for c in col[1:]:
                c.number_format = "#,##0;(#,##0);-"
    ws.freeze_panes = "A2"


def write_excel(res: dict, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fin = res["finished"]
    cols = ["date", "form_no", "spk", "memo", "sku", "qty", "kg_basis", "material_value", "closing_add",
            "overhead", "consumables", "value"]
    memos = res["memos"].drop(columns=[c for c in ("qty_basis",) if c in res["memos"]])
    with pd.ExcelWriter(path, engine="openpyxl") as xw:
        res["report"].to_excel(xw, sheet_name="Periodic report", index=False)
        res["stock"].drop(columns=["val_qty"]).to_excel(xw, sheet_name="Stock by item", index=False)
        fin[[c for c in cols if c in fin]].to_excel(xw, sheet_name="Finished goods valued", index=False)
        memos.to_excel(xw, sheet_name="Job orders (memo)", index=False)
        (res["closings"] if len(res["closings"]) else pd.DataFrame({"info": ["no memo closed this month"]})) \
            .to_excel(xw, sheet_name="WIP closing", index=False)
        res["subcon"].to_excel(xw, sheet_name="Subcontract orders", index=False)
        pd.DataFrame(list(res["rates"].items()), columns=["rate", "amount"]).to_excel(xw, sheet_name="Overhead rates", index=False)
        summary(res["checks"]).to_excel(xw, sheet_name="Checks", index=False)
        for name, df in res["checks"].items():
            if len(df):
                df.to_excel(xw, sheet_name=f"Check - {name}"[:31], index=False)
        for ws in xw.book.worksheets:
            _format(ws)
        ws = xw.book["Periodic report"]
        for row in ws.iter_rows(min_row=2):
            if str(row[0].value).isupper() or "CONTROL" in str(row[0].value):
                for c in row:
                    c.font = Font(bold=True)
