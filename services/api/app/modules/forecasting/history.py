"""Distinguish pre-first-observation uncertainty from zero observed sales."""
from math import isfinite


def observed_history(daily):
    if not daily or any(not isfinite(v) or v < 0 for v in daily):
        raise ValueError('Invalid observed sales history')
    first = next((i for i,v in enumerate(daily) if v > 0), None)
    if first is None:
        raise ValueError('No positive recorded sales')
    return [None]*first + list(daily[first:])
