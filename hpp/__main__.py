"""Command line:  python -m hpp --data data/sample --months 2026-01 2026-02 2026-03 --out output"""
from __future__ import annotations

import argparse

from .checks import summary
from .engine import run


def main() -> None:
    ap = argparse.ArgumentParser(description="Monthly job-order cost of goods run")
    ap.add_argument("--data", default="data/sample", help="folder with master files and one sub-folder per month")
    ap.add_argument("--months", nargs="+", required=True, help="months to run in order, e.g. 2026-01 2026-02")
    ap.add_argument("--out", default="output", help="output folder")
    a = ap.parse_args()

    for res in run(a.data, a.months, a.out):
        rep = res["report"].set_index("line")["amount"]
        chk = summary(res["checks"])
        flagged = chk.loc[chk["status"] != "OK", "check"].tolist()
        print(f"{res['month']}: COGS {rep['COST OF GOODS SOLD (periodic)']:>16,.0f} | "
              f"variance {rep['VARIANCE: material used - booked material - consumables - subcontract finished goods']:>12,.0f} | "
              f"CONTROL {rep['CONTROL (must be 0)']:>6,.0f} | checks to review: {', '.join(flagged) or 'none'}")
    print(f"Reports written to {a.out}/")


if __name__ == "__main__":
    main()
