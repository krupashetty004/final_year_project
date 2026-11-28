from decimal import Decimal
from app.agents.proactive import stock_flags

def inv(**overrides):
    return {**{'available_qty':Decimal('10'),'reserved_qty':Decimal('2'),'reorder_point_qty':Decimal('4'),'unit_type':'kg'},**overrides}
def batches(**overrides):
    return {**{'sellable':Decimal('8'),'expired':Decimal(0),'expiring':Decimal(0),
        'total':Decimal('10'),'reserved':Decimal('2'),'overreserved':False},**overrides}
def kinds(i,b):
    return {x[0] for x in stock_flags(i,b)}

def test_healthy_stock():
    assert kinds(inv(),batches())==set()

def test_expiry_and_sellable_low_stock():
    assert kinds(inv(),batches(sellable=Decimal('2'),expired=Decimal('6'),expiring=Decimal('1')))=={'low_stock','expired_stock','expiry_risk'}

def test_discrepancy_does_not_imply_physical_correction():
    assert 'inventory_discrepancy' in kinds(inv(),batches(total=Decimal('11'),reserved=Decimal('3')))

def test_zero_stock_even_without_threshold():
    assert 'low_stock' in kinds(inv(available_qty=0,reserved_qty=0,reorder_point_qty=0),batches(total=0,reserved=0,sellable=0))
