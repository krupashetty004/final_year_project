import pytest
from app.modules.delivery.dispatch_window import window_fields, meets_limit


@pytest.mark.parametrize('limit', [1, 30, 1440])
def test_fixed_start_and_destination(limit):
    assert window_fields(limit) == ({'latest_min': 0}, {'latest_min': limit})


@pytest.mark.parametrize('limit', [True, False, 0, -1, 1441, 1.5, '30'])
def test_invalid_limit(limit):
    with pytest.raises(ValueError):
        window_fields(limit)


def test_unconstrained():
    assert window_fields(None) == ({}, {})
    assert meets_limit({'status': 'feasible'}, None)
    assert not meets_limit({'status': 'infeasible'}, None)


@pytest.mark.parametrize('duration,start,end,valid', [(30,0,30,True),(31,0,31,False),(30,1,31,False),(29,0,30,False),(None,0,30,False),(30.0,0,30,False),(-1,0,-1,False)])
def test_post_solver_check(duration, start, end, valid):
    route={'status':'feasible','estimated_travel_and_wait_minutes':duration,'stops':[{'arrival_min':start},{'arrival_min':end}]}
    assert meets_limit(route,30) is valid
