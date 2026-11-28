from decimal import Decimal
from random import Random
import pytest
from app.modules.commerce.partial_damage import damage_quantity,split_return


def test_fractional_split():
    assert damage_quantity('0.125','1','kg')==Decimal('.125')
    assert damage_quantity('0','1','pcs')==0
    assert damage_quantity(None,'2','pcs',whole=True)==2
    assert split_return(10,4,2,'.125',5,2)==(Decimal('9.875'),Decimal(2),Decimal('4.875'))


@pytest.mark.parametrize('v,q,u',[('1.001','1','kg'),('-1','1','kg'),('0.0001','1','kg'),('0.5','2','pcs'),('NaN','1','kg'),('Infinity','1','kg'),('bad','1','kg'),('0','0','kg')])
def test_invalid_damage(v,q,u):
    with pytest.raises(ValueError):damage_quantity(v,q,u)


@pytest.mark.parametrize('args',[(10,4,2,3,5,2),(10,4,5,1,8,0),(10,4,2,1,4,3),(10,11,2,1,5,0),(10,4,2,-1,5,0)])
def test_invalid_return(args):
    with pytest.raises(ValueError):split_return(*args)


def test_random_conservation():
    rng=Random(33)
    for _ in range(1000):
        q=Decimal(rng.randint(1,10000))/1000; d=Decimal(rng.randint(0,int(q*1000)))/1000
        h=Decimal(rng.randint(0,10000))/1000; free=Decimal(rng.randint(0,10000))/1000
        a,r,b=split_return(q+h+free,q+h,q,d,q+h+free,h)
        assert r==h and b==a and a-r==free+q-d
