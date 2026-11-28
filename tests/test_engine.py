import shutil
import subprocess
import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from hpp import run  # noqa: E402
from hpp.stock_card import classify  # noqa: E402

MONTHS = ["2026-01", "2026-02", "2026-03"]


@pytest.fixture(scope="module")
def data_dir(tmp_path_factory):
    d = tmp_path_factory.mktemp("data")
    subprocess.run([sys.executable, str(ROOT / "scripts" / "make_sample_data.py"), str(d)], check=True)
    return d


@pytest.fixture(scope="module")
def results(data_dir, tmp_path_factory):
    out = tmp_path_factory.mktemp("out")
    return {r["month"]: r for r in run(data_dir, MONTHS, out)}


def line(res, name):
    return res["report"].set_index("line").loc[name, "amount"]


def test_control_is_zero_every_month(results):
    for m in MONTHS:
        assert abs(line(results[m], "CONTROL (must be 0)")) < 1, m


def test_periodic_cogs_equals_perpetual(results):
    for m in MONTHS:
        r = results[m]
        assert line(r, "COST OF GOODS SOLD (periodic)") == pytest.approx(
            line(r, "Cost of goods sold - perpetual (sales x average cost + expensed items)"), abs=1)


@pytest.mark.parametrize("form,source", [
    ("BPB-2601-001", "purchase"), ("SJ-MO-2601-001", "to_subcon"), ("MH-2601-001", "from_subcon"),
    ("SJ-2601-001", "sales"), ("SJ/RT/2601/001", "sales_return"), ("BPOP-FL-1", "issue_consumable"),
    ("BPBB-SL-1", "issue_material"), ("BSTHP-1", "printed_in"), ("BPHP-1", "printed_out"),
    ("BSTBJ-1", "finished_goods"), ("XYZ-1", "unknown"),
])
def test_form_classification(form, source):
    assert classify(form) == source


def test_import_valued_at_tax_rate_plus_landed_cost(data_dir):
    from hpp.purchases import load_tax_rates, value_receipts
    rec = value_receipts(data_dir / "2026-01" / "purchases.csv", load_tax_rates(data_dir / "tax_rates.csv"))
    row = rec.set_index("form_no").loc["BPB-2601-002"]
    assert row["value"] == pytest.approx(1_500 * 16_255 + 600_000)


def test_subcontract_returns_value_by_area_and_closes(results):
    jan = results["2026-01"]["subcon"].set_index("po").loc["PO-SC-2601"]
    assert jan["returned_value"] == pytest.approx(jan["sent_value"] / 2)  # half the area came back
    feb = results["2026-02"]["subcon"].set_index("po").loc["PO-SC-2601"]
    assert feb["closed"] and feb["outstanding"] == pytest.approx(0)


def test_earlier_bookings_are_not_revalued(results):
    jan = results["2026-01"]["memos"].set_index("memo").loc["M-2601-01", "booked_value"]
    feb_rows = results["2026-02"]["finished"]
    feb_rows = feb_rows[feb_rows["memo"] == "M-2601-01"]["material_value"].sum()
    feb = results["2026-02"]["memos"].set_index("memo").loc["M-2601-01", "booked_value"]
    assert feb == pytest.approx(jan + feb_rows)


def test_wip_closing_rule(results):
    jan = results["2026-01"]["closings"].set_index("memo")
    assert jan.loc["M-2512-07", "treatment"].startswith("expensed")
    assert line(results["2026-01"], "VARIANCE: material used - booked material - consumables - subcontract finished goods") \
        == pytest.approx(jan.loc["M-2512-07", "leftover"])
    feb = results["2026-02"]["closings"].set_index("memo")
    assert abs(feb.loc["M-2601-02", "leftover_pct"]) < 0.02
    review = results["2026-03"]["review"].set_index("memo")
    assert "M-2602-04" in review.index and review.loc["M-2602-04", "leftover_pct"] >= 0.02


def test_missing_spk_is_flagged_and_breaks_control(data_dir, tmp_path):
    bad = tmp_path / "data"
    shutil.copytree(data_dir, bad)
    mv = pd.read_csv(bad / "2026-01" / "stock_movements.csv", dtype=str)
    mv.loc[mv["form_no"] == "BPBB-SL-2601-004", "spk"] = ""  # material issued without an SPK
    mv.to_csv(bad / "2026-01" / "stock_movements.csv", index=False)
    res = run(bad, ["2026-01"], tmp_path / "out")[0]
    assert len(res["checks"]["Production form without SPK"]) == 1
    assert abs(line(res, "CONTROL (must be 0)")) > 1
