# Job-Order Product Costing for a Roll Converter (Python)

Monthly cost of goods (HPP) engine for a manufacturer that prints and slits jumbo paper rolls into thermal rolls and labels. It turns raw ERP stock movements into a valued stock report, job-order (memo) costs, work in progress and a periodic cost-of-goods report that must balance to zero every month.

> **Data in this repository is fictional.** The engine is a clean, generic rewrite of a costing system I built and ran in production; all items, prices, vendors, accounts and quantities in `data/sample` belong to a made-up company ("PT Contoh Label").

[Bahasa Indonesia](README.id.md) · [Methodology](docs/methodology.md)

## The problem

The company's ERP records only goods in and goods out. It has no costing module. Cost of goods was therefore built by hand every month from tens of thousands of movement lines:

- raw materials valued in three units at once (roll, kg, m²);
- jumbo rolls sent to subcontractors for cutting and coming back in other sizes;
- one customer order (memo) passing through two production stages (printing, then slitting) over several months;
- factory overhead from the trial balance spread over output;
- leftover material of finished orders lingering in work in progress.

## What the engine does

| Step | Rule implemented |
| --- | --- |
| Item master | Cleans item types and remarks; decides whether each item is valued per unit or per kg; computes area per roll. |
| Stock card | Classifies every movement by its form number (receipt, issue, return, subcontract, finished goods, sales, adjustment). |
| Purchases | Converts foreign-currency receipts at the weekly **tax exchange rate** and adds freight and import cost (landed cost). |
| Average cost | Monthly weighted average per item, recomputed after subcontract receipts. |
| Subcontracting | Material sent out is accumulated per purchase order; what returns takes that cost **in proportion to area**, plus a cutting tariff per kg or a finishing tariff per roll. Leftover value is cleared when the order closes. |
| Job orders | Material is accumulated per memo since it opened, through the printing stage (printed jumbo) and the slitting stage. Finished rolls are valued at the memo's **remaining** cost per roll, so rolls booked in earlier months are never revalued. |
| WIP closing | A memo whose orders are all closed and whose leftover is below 2% of its material is closed automatically: into this month's finished goods, or into cost of goods if nothing was finished this month. Larger leftovers go to a review list. |
| Overhead | Trial-balance overhead less subcontract cost already charged at tariff, absorbed per kg of output. Consumables of the printing division are charged only to printed products. |
| Report & control | Periodic report (material used → goods available → cost of goods sold) compared with the perpetual valuation. **CONTROL = closing stock by flow − closing stock by item, must be 0.** |
| Checks | Unknown forms, items missing from master, production forms without SPK, negative stock, stock without price, receipt quantity mismatches, printed jumbo in vs out, memos kept in WIP. |

## Results in production (real data, not included)

| | Before (manual Excel, estimate) | After (this engine) |
| --- | --- | --- |
| Monthly close of cost of goods | ~59 hours (~7.4 working days) | ~5 hours, of which ~7 minutes of computing |
| Re-running earlier months after a late correction | days | ~1 hour, unattended |
| Control (stock by flow vs by item) | checked by hand | **0 for 10 consecutive months** |
| Material used vs booked to finished goods | patched by monthly manual adjustment | within about **±0.1%** of material used every month after the first (the first month absorbed the clean-up of earlier years) |

## Quick start

```bash
pip install -r requirements.txt
python scripts/make_sample_data.py              # writes data/sample (3 fictional months)
python -m hpp --data data/sample --months 2026-01 2026-02 2026-03 --out output
python -m pytest -q                             # 18 tests
```

Console output with the sample data:

```
2026-01: COGS       30,683,064 | variance       60,000 | CONTROL      0 | checks to review: none
2026-02: COGS       19,527,016 | variance            0 | CONTROL      0 | checks to review: none
2026-03: COGS       28,662,249 | variance           -0 | CONTROL      0 | checks to review: Closed memo kept in WIP (review)
```

January's variance of 60,000 is the leftover of a December memo closed and expensed under the 2% rule. In March one memo closes with 2.6% leftover and is listed for review instead of being closed.

Each month writes `output/hpp_report_<month>.xlsx` with: periodic report, stock by item, finished goods valued, job orders, WIP closing, subcontract orders, overhead rates and one sheet per check that found something. The closing state (stock, subcontract orders, memos) is saved in `output/state/<month>/` and is the opening of the next month.

## Input files

| File | Content |
| --- | --- |
| `item_master.csv` | sku, description, type (`rm` raw material, `sp` supporting, `fg` finished, `wip` printed jumbo), uom, valuation_unit (`unit`/`kg`), remark, length, width, gsm, kg per unit |
| `opening_stock.csv`, `opening_memos.csv` | opening balances and open job orders |
| `spk_listing.csv` | production order (SPK) → memo, finished item, quantity ordered, status, close date |
| `subcon_orders.csv` | subcontract orders: service (`cut`/`finish`), tariff, close date |
| `tax_rates.csv` | weekly tax exchange rates |
| `<month>/stock_movements.csv` | date, form number, sku, qty, kg (in > 0, out < 0), SPK, purchase order |
| `<month>/purchases.csv` | receipts with currency, amount, freight, import cost |
| `<month>/trial_balance.csv` | factory overhead accounts: debit, credit |

## Project layout

```
hpp/            engine (master, stock_card, purchases, subcon, job_order, overhead, engine, report, checks)
scripts/        sample data generator
data/sample/    fictional 3-month data set (created by scripts/make_sample_data.py)
tests/          pytest suite
docs/           methodology
```

Rules that differ between companies (closing threshold, tariffs, subcontract account) are in `hpp/config.py`.

## Author

Lensy Fajarwati, cost accountant (12 years): HPP reporting, BOM variance, margin analysis and Python automation of ERP data.

License: MIT
