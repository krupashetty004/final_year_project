from decimal import Decimal
from random import Random
import pytest
from app.modules.inventory.ledger import verified_free


def test_valid_excludes_unsellable():
    assert verified_free({'available_qty':10,'reserved_qty':3}, {'total':10,'reserved':3,'sellable':4,'overreserved':False,'mismatched':False})==Decimal(4)


@pytest.mark.parametrize('field,value', [('total',11),('reserved',2),('sellable',8),('sellable',-1),('sellable','NaN'),('overreserved',True),('mismatched',True)])
def test_inconsistent_batches(field,value):
    totals={'total':10,'reserved':3,'sellable':4,'overreserved':False,'mismatched':False}
    totals[field]=value
    with pytest.raises(ValueError):verified_free({'available_qty':10,'reserved_qty':3},totals)


def test_empty_and_invalid_listing():
    totals={'total':0,'reserved':0,'sellable':0,'overreserved':False,'mismatched':False}
    assert verified_free({'available_qty':0,'reserved_qty':0},totals)==0
    with pytest.raises(ValueError):verified_free({'available_qty':0,'reserved_qty':1},totals)


def test_randomized_consistency():
    rng=Random(27)
    for _ in range(1000):
        total=Decimal(rng.randrange(100000))/1000
        held=total/2
        free=(total-held)/2
        inv={'available_qty':total,'reserved_qty':held}
        evidence={'total':total,'reserved':held,'sellable':free,'overreserved':False,'mismatched':False}
        assert verified_free(inv,evidence)==free
        with pytest.raises(ValueError):verified_free(inv,{**evidence,'total':total+Decimal('.001')})
