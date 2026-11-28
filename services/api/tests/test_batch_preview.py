import pytest
from app.modules.delivery.batch_preview import plan_batch


def matrix(n=5):
    return [[0 if i==j else 60 for j in range(n)] for i in range(n)], [[0 if i==j else 100 for j in range(n)] for i in range(n)]


def test_precedence_capacity_and_service():
    d,k=matrix(); r=plan_batch(d,k,2,[2,3],5,[30,30])
    assert r['status']=='feasible' and r['node_order']==[0,1,2,3,4]
    assert r['arrival_minutes']==[0,1,7,13,17] and r['combined_load_kg']=='5'


def test_capacity_exceeded():
    assert plan_batch(*matrix(),2,[2,3],4,[30,30])['status']=='capacity_exceeded'


def test_deadline_changes_drop_order():
    r=plan_batch(*matrix(),2,[2,3],5,[30,13]);assert r['node_order']==[0,1,2,4,3]


def test_infeasible_deadline():
    assert plan_batch(*matrix(),2,[2,3],5,[12,12])['status']=='infeasible'


def test_shared_pickup():
    r=plan_batch(*matrix(4),1,[2,3],5,[30,30]);assert r['arrival_minutes']==[0,1,7,11]


def test_directed_unreachable():
    d,k=matrix();d[0][1]=k[0][1]=None
    assert plan_batch(d,k,2,[2,3],5,[30,30])['node_order'][1]==2
    d[0][2]=k[0][2]=None
    assert plan_batch(d,k,2,[2,3],5,[30,30])['status']=='infeasible'


@pytest.mark.parametrize('loads,capacity,deadlines',[([0,1],5,[30,30]),([1,2],float('nan'),[30,30]),([1,2],5,[True,30]),([1,2],5,[30,1441])])
def test_invalid(loads,capacity,deadlines):
    with pytest.raises(ValueError):plan_batch(*matrix(),2,loads,capacity,deadlines)


def test_invalid_matrix():
    d,k=matrix();d[1][2]=None
    with pytest.raises(ValueError):plan_batch(d,k,2,[2,3],5,[30,30])


def test_max_pickups():
    r=plan_batch(*matrix(9),6,[2,3],5,[60,60]);assert r['node_order']==list(range(9))
