"""COD cancellation eligibility; cash return is an operator attestation only."""


def return_mode(order_status, delivery_status, payment, no_cash, refunded):
    if type(no_cash) is not bool or (refunded is not None and (type(refunded) is not int or refunded <= 0)):
        raise ValueError('Invalid cash attestation')
    if not payment or payment['collected_at'] is not None:
        raise ValueError('Cash reconciliation required')
    if no_cash and refunded is None:
        if order_status in ('picking_up', 'picked_up') and delivery_status == order_status and payment['status'] == 'pending':
            return 'returned_cancelled'
    elif not no_cash and refunded is not None:
        if order_status == 'picked_up' and delivery_status == 'arrived' and payment['status'] == 'cash_reported' and refunded == payment['amount_paise']:
            return 'cash_return_cancelled'
    raise ValueError('Return requires matching custody state and exact cash attestation')
