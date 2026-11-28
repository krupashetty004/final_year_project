"""Read-only FEFO expiry scenario, using free batch stock and observed sales.

Not a demand guarantee or an instruction to move physical stock.
"""
from decimal import Decimal, ROUND_HALF_UP
from datetime import timedelta

ZERO = Decimal(0)


def quantity(value):
    result = Decimal(str(value))
    if not result.is_finite() or result < 0:
        raise ValueError('Expected finite nonnegative quantity')
    return result


def project(batches, daily, today, horizon=7, policy='fefo'):
    if not 1 <= horizon <= 30 or len(daily) != horizon or policy not in ('fefo', 'fifo'):
        raise ValueError('Invalid scenario')
    rows = []
    ids = set()
    for b in batches:
        key = str(b['id'])
        if key in ids:
            raise ValueError('Duplicate batch')
        ids.add(key)
        remaining, held = quantity(b['remaining_qty']), quantity(b['held'])
        cost = quantity(b['cost_price_paise'])
        if held > remaining or cost != cost.to_integral_value():
            raise ValueError('Invalid reservation or cost')
        expiry = b['expiry_date']
        if b['status'] not in ('active', 'expiring_soon') or (expiry is not None and expiry < today):
            continue
        rows.append({'id': key, 'expiry': expiry, 'created': b['created_at_utc'], 'free': remaining-held, 'cost': cost})
    initial = sum((r['free'] for r in rows), ZERO)
    sold = expired = loss = unmet = ZERO
    for index, demand in enumerate(daily):
        day = today + timedelta(days=index)
        demand = quantity(demand)
        eligible = [r for r in rows if r['free'] and (r['expiry'] is None or r['expiry'] >= day)]
        if policy == 'fefo':
            eligible.sort(key=lambda r: (r['expiry'] is None, r['expiry'] or day, r['created'], r['id']))
        else:
            eligible.sort(key=lambda r: (r['created'], r['id']))
        for r in eligible:
            take = min(demand, r['free'])
            r['free'] -= take
            demand -= take
            sold += take
        unmet += demand
        for r in rows:
            if r['expiry'] is not None and r['expiry'] <= day:
                expired += r['free']
                loss += r['free'] * r['cost']
                r['free'] = ZERO
    remaining = sum((r['free'] for r in rows), ZERO)
    assert initial == sold + expired + remaining
    return {'initial_free_qty': str(initial), 'sold_qty': str(sold), 'expired_qty': str(expired),
            'remaining_qty': str(remaining), 'unmet_qty': str(unmet),
            'expired_cost_paise': int(loss.quantize(Decimal(1), rounding=ROUND_HALF_UP))}


def scenarios(batches, observed_qty, observed_days, today):
    """Constant observed-sales scenarios, not a calibrated probability interval."""
    if not 0 <= observed_days <= 28:
        raise ValueError('Invalid observed days')
    total = quantity(observed_qty)
    if observed_days < 3:
        return {'status': 'insufficient_history', 'observed_sale_days': observed_days}
    # Quantize before allocation to avoid recurring Decimal fractions.
    rate = (total / 28).quantize(Decimal('.001'), rounding=ROUND_HALF_UP)
    return {'status': 'scenario_only', 'observed_sale_days': observed_days,
            'daily_observed_sales_rate': str(rate),
            'scenarios': {name: project(batches, [(rate * factor).quantize(Decimal('.001'), rounding=ROUND_HALF_UP)]*7, today)
                          for name, factor in [('low', Decimal('.5')), ('base', Decimal(1)), ('high', Decimal('1.5'))]}}
