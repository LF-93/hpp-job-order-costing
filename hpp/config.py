"""Settings for the costing run.

Every rule that differs between companies lives here, so the engine itself
stays generic. Values below are illustrative defaults used by the sample data.
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Settings:
    # A closed job order (memo) whose leftover material is below this share of
    # the material it consumed is closed automatically into cost of goods.
    wip_close_threshold: float = 0.02

    # Subcontract tariffs. Cutting tariff per kg of output comes from the
    # subcontract order; this default is used when an order has none.
    default_cut_tariff_per_kg: float = 550.0
    # Finishing-service tariff per output unit of measure (roll, sheet, ...).
    service_tariff_per_uom: dict = field(default_factory=lambda: {"roll": 200.0, "sheet": 82.0})

    # Trial-balance account that records subcontract invoices (cash basis).
    # It is reported as a control figure only; subcontract cost is charged
    # to inventory at tariff, and the overhead pool is reduced by the same amount.
    subcon_account: str = "OH-04"

    # Rounding tolerance (in currency) for control checks.
    tolerance: float = 1.0


DEFAULT_SETTINGS = Settings()
