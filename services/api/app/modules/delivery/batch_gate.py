"""Per-order custody barriers for a two-order assignment group."""

TERMINAL = frozenset(('cancelled', 'delivered', 'released'))


def check_action(action, sibling_state, first_drop):
    if sibling_state not in TERMINAL | {'assigned', 'accepted', 'picking_up', 'picked_up', 'arrived'}:
        raise ValueError('Unknown sibling custody state')
    if action == 'pickup' and sibling_state == 'assigned':
        raise ValueError('Accept both batch orders before pickup')
    if action == 'release' and sibling_state not in TERMINAL | {'assigned', 'accepted'}:
        raise ValueError('Batch custody has started; use incident handling')
    if action == 'arrive':
        if sibling_state not in TERMINAL | {'picked_up', 'arrived'}:
            raise ValueError('Complete all batch pickups before arrival')
        if not first_drop and sibling_state not in TERMINAL:
            raise ValueError('Settle the first batch delivery before the second arrival')
    if action not in ('pickup', 'release', 'arrive'):
        raise ValueError('Unknown batch action')
