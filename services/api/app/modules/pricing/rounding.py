"""Round approved proposal candidates without reversing their direction."""


def rounded_price(inv, proposal):
    p = proposal.get('proposed_price_paise')
    if proposal.get('status') != 'approval_required' or type(p) is not int:
        return None
    current = inv['selling_price_paise']
    floor = max(1, (current*9+9)//10, (inv['cost_price_paise']*(10000+inv['min_margin_bps'])+9999)//10000)
    ceiling = min(inv['mrp_paise'], current*11//10)
    if not floor <= p <= ceiling or p == current:
        return None
    # Whole-rupee rounding is a preference, not a reason to reverse a
    # markdown or increase. Preserve exact paise when no such price exists.
    if p < current:
        ceiling = min(ceiling, current-1)
    else:
        floor = max(floor, current+1)
    lo = (floor+99)//100*100
    hi = ceiling//100*100
    if lo > hi:
        return p
    return max(lo, min(hi, (p+50)//100*100))
