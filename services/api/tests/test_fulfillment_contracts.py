from decimal import Decimal
import pytest
from app.modules.commerce.lifecycle import tariff,split_revenue,CommerceError
from app.modules.commerce.fulfillment_router import DeliveryConfirmation,Assignment,require
from fastapi import HTTPException
from types import SimpleNamespace

def test_tariff_per_store():
    assert tariff([{'latitude':12.,'longitude':77.}]*2,12.,77.)==4000
    with pytest.raises(CommerceError): tariff([{'latitude':13.,'longitude':77.}],12.,77.)

def test_split_revenue():
    parts=split_revenue(101,[Decimal('.333'),Decimal('.667')])
    assert parts==[33,68] and sum(parts)==101
    assert split_revenue(1,[Decimal(1),Decimal(1),Decimal(1)])==[0,0,1]

def test_contracts_and_roles():
    with pytest.raises(ValueError): DeliveryConfirmation(latitude=91,longitude=77,address='test address',expected_fee_paise=2000)
    with pytest.raises(ValueError): Assignment(verified_load_kg=0)
    with pytest.raises(HTTPException): require(SimpleNamespace(role='customer'),'admin')
