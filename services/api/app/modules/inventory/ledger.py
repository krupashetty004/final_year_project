"""Validate recorded batch evidence; not a measurement of physical inventory."""
from decimal import Decimal


def verified_free(inventory, totals):
    values = [Decimal(str(v)) for v in (inventory['available_qty'], inventory['reserved_qty'], totals['total'], totals['reserved'], totals['sellable'])]
    if any(not v.is_finite() or v < 0 for v in values):
        raise ValueError('Invalid ledger quantity')
    on_hand, held, batch_total, batch_held, sellable = values
    if (held > on_hand or on_hand != batch_total or held != batch_held or totals['overreserved']
            or sellable > on_hand-held or totals['mismatched']):
        raise ValueError('Inventory ledger requires reconciliation')
    return sellable
