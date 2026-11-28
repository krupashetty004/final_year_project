from decimal import Decimal
from uuid import UUID
from pydantic import BaseModel,Field,model_validator

class CheckoutLine(BaseModel):
    inventory_id:UUID
    quantity:Decimal=Field(gt=0,le=1000000,allow_inf_nan=False)
    expected_unit_price_paise:int=Field(gt=0,le=100000000)
    @model_validator(mode='after')
    def scale(self):
        if self.quantity != self.quantity.quantize(Decimal('.001')): raise ValueError('quantity supports at most three decimals')
        return self

class CheckoutRequest(BaseModel):
    idempotency_key:str=Field(min_length=8,max_length=128,pattern=r'^[A-Za-z0-9._:-]+$')
    items:list[CheckoutLine]=Field(min_length=1,max_length=30)
    @model_validator(mode='after')
    def unique(self):
        if len({x.inventory_id for x in self.items}) != len(self.items): raise ValueError('duplicate inventory entries')
        return self
