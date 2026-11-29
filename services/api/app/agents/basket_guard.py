"""Independently reconcile optimizer output with the exact request and live offers."""
from decimal import Decimal


def checked_basket(plan, requested, offers, facts, budget, strategy):
    """Reject unsafe proposals before constructing any checkout lines."""
    def require(condition):
        if not condition:
            raise ValueError('Basket evidence mismatch')

    def integer(value):
        return type(value) is int and value >= 0

    try:
        require(plan['status'] in ('optimal', 'feasible'))
        items = {r['product_id']: r for r in requested}
        source = {(o.store_id, o.product_id): o for o in offers}
        require(len(items) == len(requested) and len(source) == len(offers))
        require(isinstance(plan['items'], list) and len(plan['items']) == len(items))
        seen, inventory_ids, stores, lines, enriched = set(), set(), {}, [], []
        merchandise = 0
        for line in plan['items']:
            pid, sid = line['product_id'], line['store_id']
            require(pid in items and pid not in seen and (sid, pid) in source)
            item, offer, fact = items[pid], source[sid, pid], facts[sid, pid]
            quantity = line['quantity_milli']
            require(integer(quantity) and quantity == item['quantity_milli'] and 0 < quantity <= offer.available_milli)
            require(line['unit_type'] == item['unit_type'] == offer.unit_type)
            price = offer.unit_price_paise
            cost = (price * quantity + 999) // 1000
            require(integer(price) and price > 0 and integer(line['price_paise']) and line['price_paise'] == cost)
            require(type(fact['unit_price_paise']) is int and fact['unit_price_paise'] == price)
            stock_id = fact['inventory_id']
            require(isinstance(stock_id, str) and bool(stock_id) and stock_id not in inventory_ids)
            pair = (offer.delivery_paise, offer.eta_minutes)
            require(all(integer(v) for v in pair) and (sid not in stores or stores[sid] == pair))
            stores[sid] = pair
            seen.add(pid)
            inventory_ids.add(stock_id)
            merchandise += cost
            details = {k: fact[k] for k in ('inventory_id', 'store_name', 'distance_km', 'unit_price_paise')}
            for key in ('product_name','product_brand','product_category','mrp_paise'):
                if fact.get(key) is not None:
                    details[key] = fact[key]
            enriched.append({**line, **details})
            lines.append({'inventory_id': stock_id, 'quantity': str(Decimal(quantity)/1000), 'expected_unit_price_paise': price})
        fee = sum(v[0] for v in stores.values())
        eta = max(v[1] for v in stores.values())
        require(seen == set(items) and 1 <= len(stores) <= 10)
        require(strategy != 'single_store' or len(stores) == 1)
        require(plan['stores'] == sorted(stores))
        for key, expected in [('delivery_paise', fee), ('total_paise', merchandise+fee), ('estimated_eta_minutes', eta)]:
            require(integer(plan[key]) and plan[key] == expected)
        require(budget is None or merchandise+fee <= budget)
        return {**plan, 'items': enriched}, lines
    except (KeyError, TypeError, AttributeError, ArithmeticError) as exc:
        raise ValueError('Basket evidence mismatch') from exc
