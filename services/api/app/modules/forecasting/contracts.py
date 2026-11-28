from datetime import date
from decimal import Decimal
from pydantic import BaseModel, Field, model_validator

class ForecastRequest(BaseModel):
    history: list[float] = Field(min_length=28)
    last_date: date
    category: str = Field(min_length=1,max_length=100)
    horizon: int = Field(default=7,ge=1,le=30)
    @model_validator(mode='after')
    def validate_history(self):
        import math
        if any(not math.isfinite(x) or x < 0 for x in self.history): raise ValueError('history must be finite and nonnegative')
        return self

class ReplenishmentRequest(BaseModel):
    forecasts: list[float] = Field(min_length=1,max_length=30)
    on_hand: Decimal = Field(ge=0,allow_inf_nan=False)
    reserved: Decimal = Field(ge=0,allow_inf_nan=False)
    incoming: Decimal = Field(ge=0,allow_inf_nan=False)
    lead_days: int = Field(ge=1,le=30)
    daily_error_std: Decimal = Field(ge=0,allow_inf_nan=False)
    pack_size: Decimal = Field(gt=0,allow_inf_nan=False)
    @model_validator(mode='after')
    def validate_inputs(self):
        import math
        if self.reserved > self.on_hand or self.lead_days > len(self.forecasts) or any(not math.isfinite(x) or x < 0 for x in self.forecasts): raise ValueError('invalid reservation or forecast coverage')
        return self
