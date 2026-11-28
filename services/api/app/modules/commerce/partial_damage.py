"""Classify exact physically returned quantities without creating sellable stock."""
from decimal import Decimal, InvalidOperation


def damage_quantity(value, reserved, unit, *, whole=False):
    try:
        q=Decimal(str(reserved)) if whole else Decimal(str(value))
        held=Decimal(str(reserved))
    except (InvalidOperation, ValueError) as exc:
        raise ValueError('Invalid damaged quantity') from exc
    if not q.is_finite() or not held.is_finite() or held<=0 or q<0 or q>held:
        raise ValueError('Damaged quantity exceeds original reservation')
    if q!=q.quantize(Decimal('.001')) or (unit=='pcs' and q!=q.to_integral_value()):
        raise ValueError('Invalid damaged quantity precision for unit')
    return q


def split_return(on_hand, held, original, damaged, batch_remaining, other_held):
    a,r,q,d,b,h=(Decimal(str(v)) for v in (on_hand,held,original,damaged,batch_remaining,other_held))
    if any(not v.is_finite() or v<0 for v in (a,r,q,d,b,h)) or not 0<q<=r<=a or d>q or q+h>b:
        raise ValueError('Return would violate recorded inventory or another reservation')
    return a-d,r-q,b-d
