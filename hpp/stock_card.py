"""Stock card: classify every movement by its form number."""
from __future__ import annotations

import pandas as pd

# Order matters: the first matching rule wins.
# (kind, pattern, source)  kind = "prefix" or "contains"
RULES = [
    ("contains", "/RT/", "sales_return"),
    ("prefix", "SJ-MO", "to_subcon"),
    ("prefix", "MH-", "from_subcon"),
    ("prefix", "BPB-", "purchase"),
    ("prefix", "RT-", "purchase_return"),
    ("prefix", "BPOP", "issue_consumable"),
    ("prefix", "BROP", "return_consumable"),
    ("prefix", "BPBB", "issue_material"),
    ("prefix", "BPBP", "issue_material"),
    ("prefix", "BRBB", "return_material"),
    ("prefix", "BRBP", "return_material"),
    ("prefix", "BSTHP", "printed_in"),
    ("prefix", "BPHP", "printed_out"),
    ("prefix", "BSTBJ", "finished_goods"),
    ("prefix", "SJ-", "sales"),
    ("prefix", "ADJ-", "adjustment"),
]


def classify(form_no: str) -> str:
    f = str(form_no).upper()
    for kind, pattern, source in RULES:
        if (kind == "prefix" and f.startswith(pattern)) or (kind == "contains" and pattern in f):
            return source
    return "unknown"


def division(form_no: str, spk: str = "") -> str:
    """Production division: printing (flexo) or slitting."""
    text = f"{form_no} {spk}".upper()
    if "-FL" in text or str(spk).upper().startswith("SPKFL"):
        return "printing"
    if "-SL" in text or str(spk).upper().startswith("SPKSL"):
        return "slitting"
    return "other"


def load_movements(path, master: pd.DataFrame) -> pd.DataFrame:
    """Read stock movements (signed: in > 0, out < 0) and classify them."""
    mv = pd.read_csv(path, dtype={"spk": str, "po": str})
    mv["spk"] = mv["spk"].fillna("")
    mv["po"] = mv["po"].fillna("")
    mv["source"] = mv["form_no"].map(classify)
    mv["division"] = [division(f, s) for f, s in zip(mv["form_no"], mv["spk"])]
    mv["type"] = mv["sku"].map(master["type"]).fillna("?")
    mv["area_m2"] = mv["qty"] * mv["sku"].map(master["area_m2"]).fillna(0.0)
    return mv


def closing_quantities(opening: pd.DataFrame, mv: pd.DataFrame) -> pd.DataFrame:
    """Closing qty/kg per SKU = opening + all movements of the month."""
    moves = mv.groupby("sku")[["qty", "kg"]].sum()
    op = opening.set_index("sku")[["qty", "kg"]]
    out = op.add(moves, fill_value=0.0).reset_index()
    return out
