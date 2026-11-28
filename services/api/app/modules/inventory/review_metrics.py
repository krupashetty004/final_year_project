"""Aggregate operational review outcomes, not unbiased recognition accuracy."""
from collections import Counter


def summarize_reviews(rows):
    counts=Counter()
    for row in rows:
        action=row['owner_action']
        if action not in ('pending','confirmed','corrected','rejected'):
            raise ValueError('Unknown review action')
        counts['regions']+=1
        counts[action]+=1
        counts['abstained']+=int(bool(row['is_unknown']))
        if action=='pending':continue
        counts['reviewed']+=1
        if action!='rejected' and row['selected_product_id'] is not None:
            counts['identity_labels']+=1
            matches=row['top_matches_json'] or []
            label=str(row['selected_product_id'])
            counts['top1_agreement']+=int(bool(matches) and str(matches[0]['product_id'])==label)
            counts['top5_agreement']+=int(any(str(m['product_id'])==label for m in matches[:5]))
        if (row['is_unknown'] or action in ('corrected','rejected')) and row['image_eligible']:
            counts['consented_feedback_regions']+=1
    keys=('regions','pending','confirmed','corrected','rejected','abstained','reviewed','identity_labels','top1_agreement','top5_agreement','consented_feedback_regions')
    return {**{k:counts[k] for k in keys},
        'top1_review_agreement':counts['top1_agreement']/counts['identity_labels'] if counts['identity_labels'] else None,
        'top5_review_agreement':counts['top5_agreement']/counts['identity_labels'] if counts['identity_labels'] else None,
        'notice':'Merchant-selected reviewed regions only; selection bias and label error possible. Not independent SKU accuracy.'}
