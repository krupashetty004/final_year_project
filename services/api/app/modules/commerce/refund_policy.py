"""Conservative whole-parcel write-off and full COD refund policy."""
from decimal import Decimal


def damage_scope(returned, damaged, sellable, attested):
    returned, damaged = list(returned), list(damaged)
    if len(set(returned)) != len(returned) or len(set(damaged)) != len(damaged):
        raise ValueError('Duplicate store')
    if not set(damaged) <= set(returned):
        raise ValueError('Damaged stores must be physically returned')
    if type(sellable) is not bool or type(attested) is not bool:
        raise ValueError('Explicit attestations required')
    if sellable != (not damaged) or attested != bool(damaged):
        raise ValueError('Verify sellable goods or segregated whole damaged parcels')
    return set(damaged)


def writeoff_quantities(on_hand, reserved, quantity, remaining, other_held):
    values = [Decimal(str(x)) for x in (on_hand, reserved, quantity, remaining, other_held)]
    if any(not x.is_finite() or x < 0 for x in values):
        raise ValueError('Invalid ledger quantities')
    a, r, q, b, h = values
    if q <= 0 or r > a or q > r or q + h > b:
        raise ValueError('Write-off would violate another reservation')
    return a-q, r-q, b-q


def full_refund(order_status, delivery_status, payment, amount, attested):
    if type(amount) is not int or amount <= 0 or attested is not True:
        raise ValueError('Exact positive cash and physical cash-return attestation required')
    if order_status != 'delivered' or delivery_status != 'delivered' or not payment or payment['status'] != 'collected' or payment['collected_at'] is None or amount != payment['amount_paise']:
        raise ValueError('Only a fully collected, completed COD order is eligible for full refund')
    return amount
