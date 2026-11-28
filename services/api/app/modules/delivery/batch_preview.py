"""Exact bounded two-order, all-pickups-first route preview. No assignment."""
from decimal import Decimal
from itertools import permutations
from math import ceil, isfinite


def plan_batch(durations, distances, pickup_count, loads, capacity, deadlines):
    if type(pickup_count) is not int or not 1 <= pickup_count <= 6 or len(loads) != 2 or len(deadlines) != 2:
        raise ValueError('Expected two orders and one to six unique pickups')
    n = pickup_count + 3
    if any(len(grid) != n or any(len(row) != n for row in grid) for grid in (durations, distances)):
        raise ValueError('Invalid matrix shape')
    for i in range(n):
        for j in range(n):
            a,b=durations[i][j],distances[i][j]
            if (a is None)!=(b is None) or any(v is not None and (type(v) not in (int,float) or not isfinite(v) or v<0) for v in (a,b)):
                raise ValueError('Invalid matrix arc')
    weights=[Decimal(str(v)) for v in [*loads,capacity]]
    if any(not v.is_finite() or v<=0 for v in weights):raise ValueError('Invalid weight')
    if any(type(v) is not int or not 1<=v<=1440 for v in deadlines):raise ValueError('Invalid deadline')
    if sum(weights[:2])>weights[2]:return {'status':'capacity_exceeded'}
    best=None
    drops=(n-2,n-1)
    for pickups in permutations(range(1,pickup_count+1)):
        for end in permutations(drops):
            seq=(0,*pickups,*end); elapsed=0;distance=0.; arrivals=[0]
            for i,j in zip(seq,seq[1:]):
                if durations[i][j] is None:break
                elapsed+=ceil(durations[i][j]/60)+(5 if 1<=i<=pickup_count else 3 if i in drops else 0)
                distance+=distances[i][j];arrivals.append(elapsed)
                if j in drops and elapsed>deadlines[j-(n-2)]:break
            else:
                score=(elapsed,distance,seq)
                if best is None or score<best[0]:best=(score,arrivals)
    if best is None:return {'status':'infeasible'}
    (elapsed,distance,seq),arrivals=best
    return {'status':'feasible','node_order':list(seq),'arrival_minutes':arrivals,'estimated_minutes':elapsed,'distance_km':round(distance/1000,3),'combined_load_kg':str(sum(weights[:2]))}
