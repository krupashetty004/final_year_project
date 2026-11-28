"""Validate an incremental, operator-attested COD refund against locked payment evidence."""


def refund_balance(order_status, delivery_status, payment, previously_refunded, amount, attested, *, full_only=False):
    if type(amount) is not int or amount <= 0 or attested is not True:
        raise ValueError('Positive integer paise and physical cash-return attestation required')
    if order_status != 'delivered' or delivery_status != 'delivered' or not payment or payment['collected_at'] is None:
        raise ValueError('Only a completed, collected COD order is eligible')
    total = payment['amount_paise']
    if type(total) is not int or type(previously_refunded) is not int or not 0 <= previously_refunded < total:
        raise ValueError('No refundable balance or inconsistent refund ledger')
    expected = 'partially_refunded' if previously_refunded else 'collected'
    if payment['status'] != expected or amount > total - previously_refunded:
        raise ValueError('Refund exceeds balance or payment state is inconsistent')
    if full_only and (previously_refunded or amount != total):
        raise ValueError('Full refund requires original amount with no previous refunds')
    cumulative = previously_refunded + amount
    return {'status': 'refunded' if cumulative == total else 'partially_refunded',
            'amount_paise': amount, 'refunded_total_paise': cumulative,
            'remaining_paise': total - cumulative}
