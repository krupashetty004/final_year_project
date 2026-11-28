import pytest
from app.modules.delivery.batch_gate import check_action


@pytest.mark.parametrize('action,state,first', [
    ('pickup','accepted',True), ('pickup','picked_up',False),
    ('pickup','released',True), ('release','assigned',False),
    ('release','cancelled',True), ('arrive','picked_up',True),
    ('arrive','delivered',False), ('arrive','cancelled',False),
    ('arrive','released',False),
])
def test_allowed(action,state,first):
    assert check_action(action,state,first) is None


@pytest.mark.parametrize('action,state,first', [
    ('pickup','assigned',True), ('release','picking_up',True),
    ('release','picked_up',False), ('release','arrived',True),
    ('arrive','assigned',True), ('arrive','accepted',True),
    ('arrive','picking_up',True), ('arrive','picked_up',False),
    ('arrive','arrived',False), ('arrive','bad',True),
    ('unexpected','delivered',True),
])
def test_blocked(action,state,first):
    with pytest.raises(ValueError):check_action(action,state,first)
