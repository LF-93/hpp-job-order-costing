# Methodology

## Monthly flow

```mermaid
flowchart TD
    A[Item master] --> B[Stock card: classify movements by form number]
    P[Purchase receipts + tax exchange rate] --> C[Average cost per item]
    B --> C
    C --> S[Subcontract: value sent out per PO, value returned by area + tariff]
    S --> C2[Average cost after subcontract]
    C2 --> J[Job orders: material per memo, printing and slitting stages]
    TB[Trial balance overhead] --> O[Overhead pool = TB - subcontract at tariff]
    J --> F[Finished goods valued: remaining cost per roll + overhead per kg]
    O --> F
    F --> W{Memo closed and leftover < 2%?}
    W -- yes --> F2[Leftover added to finished goods or expensed]
    W -- no --> R[Stays in WIP / review list]
    F --> G[Finished goods average cost]
    G --> K[Periodic report and CONTROL = 0]
    R --> K
```

Months must run in order: every month starts from the closing state of the month before (stock per item, open subcontract orders, job-order ledger).

## Key formulas

**Average cost** (per valuation unit: unit or kg)

```
average cost = (opening value + receipts at landed cost ± subcontract flows) / (opening qty + received qty ± subcontract qty)
```

**Subcontract receipt**

```
base value = value sent on the PO × area received / area sent on the PO     (never more than what is left on the PO)
tariff     = cut:    kg received × tariff per kg
             finish: units received × tariff per unit
```

**Job order (memo)**

```
cost available   = printed jumbo taken by slitting + plain jumbo taken by slitting + supporting material
qty basis        = max(qty ordered, qty finished so far)
cost per roll    = (cost available − value already booked) / (qty basis − qty already booked)
finished value   = qty × cost per roll + WIP closing (if any) + kg × overhead per kg + kg × consumables per kg
```

Because the numerator and denominator remove what was already booked, a roll finished in January keeps its January value even if more material is added to the memo in February.

**WIP closing**

```
leftover   = total material of the memo − value booked to finished goods
leftover % = leftover / total material
|leftover %| < threshold (2%) and every SPK closed → close the memo
```

**Overhead**

```
overhead pool       = trial-balance overhead − subcontract cost charged at tariff
overhead per kg     = overhead pool / kg finished this month
printing consumables per kg = printing consumables / kg finished from printed memos
```

The subcontract account in the trial balance is cash-based (when invoices are paid); charging subcontract cost at tariff keeps it with the rolls that were actually cut, and the difference stays in overhead.

**Periodic report and control**

```
material used  = opening (material + at subcontractor + WIP) + purchases + cutting tariff ± adjustments
                 − closing (material + at subcontractor + WIP) − material sold
goods available = opening finished goods + material used + overhead pool + finishing tariff + returns ± adjustments
COGS (periodic) = goods available − closing finished goods + material sold

CONTROL = (opening total + purchases + trial-balance overhead ± adjustments + returns − COGS perpetual)
          − (closing stock by item + at subcontractor + WIP)          → must be 0
```

A non-zero control means value leaked somewhere, for example a production form without an SPK (see `tests/test_engine.py::test_missing_spk_is_flagged_and_breaks_control`).

## Simplifications compared with the production version

- Material returns are valued at the current month's average cost (the production version uses the price of the original issue).
- Printed jumbo is tracked inside the job order, not as a stock item with its own price.
- Sales returns and stock adjustments of finished goods are valued at the current average cost.
