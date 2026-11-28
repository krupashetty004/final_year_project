from app.modules.portal.router import valid_listing_price,AddressInput,Provision
import pytest

def test_markup_and_mrp():
    assert valid_listing_price(110,100,120,1000)
    assert not valid_listing_price(109,100,120,1000)
    assert not valid_listing_price(121,100,120,1000)

def test_address_validation():
    with pytest.raises(ValueError):AddressInput(label='Home',address='     ',latitude=12,longitude=77)
    with pytest.raises(ValueError):AddressInput(label='Home',address='Valid address',latitude=91,longitude=77)

def test_no_admin_provision():
    with pytest.raises(ValueError):Provision(email='a@example.invalid',full_name='Demo',password='long-password',role='admin')
