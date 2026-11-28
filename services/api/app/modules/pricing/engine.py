"""Pure recommendation logic; never mutates prices or bypasses merchant approval."""
from decimal import Decimal, ROUND_CEILING, ROUND_FLOOR
from pydantic import BaseModel, Field, model_validator
from typing import Literal

class PricingInput(BaseModel):
    cost_paise: int = Field(ge=0)
    current_paise: int = Field(gt=0)
    mrp_paise: int = Field(gt=0)
    min_margin_bps: int = Field(ge=0, le=100000)
    max_change_bps: int = Field(default=1000, ge=0, le=10000)
    sellable_qty: Decimal = Field(ge=0, allow_inf_nan=False)
    forecast_daily_qty: Decimal = Field(ge=0, allow_inf_nan=False)
    days_to_expiry: int | None = None
    price_already_changed_today: bool = False
    nearby_median_price_paise: int | None = Field(default=None,gt=0)
    @model_validator(mode='after')
    def valid(self):
        if self.current_paise > self.mrp_paise: raise ValueError('current price exceeds MRP')
        return self

class PricingProposal(BaseModel):
    status: Literal['approval_required','no_feasible_price','expired','no_change']
    proposed_price_paise: int | None = Field(default=None, gt=0)
    approval_required: bool
    exceptional_clearance: bool = False
    explanation: list[str]


def propose(x: PricingInput) -> PricingProposal:
    if x.days_to_expiry is not None and x.days_to_expiry <= 0:
        return PricingProposal(status='expired', approval_required=False, explanation=['Expired stock must not be sold.'])
    if x.sellable_qty == 0:
        return PricingProposal(status='no_change',proposed_price_paise=x.current_paise,approval_required=False,explanation=['No sellable stock; review replenishment before changing prices.'])
    if x.price_already_changed_today:
        return PricingProposal(status='no_change',proposed_price_paise=x.current_paise,approval_required=False,explanation=['A price change has already been applied today.'])
    current=Decimal(x.current_paise)
    lower_daily=int((current*(Decimal(10000-x.max_change_bps)/10000)).to_integral_value(rounding=ROUND_CEILING))
    upper_daily=int((current*(Decimal(10000+x.max_change_bps)/10000)).to_integral_value(rounding=ROUND_FLOOR))
    min_price=int((Decimal(x.cost_paise)*(Decimal(10000+x.min_margin_bps)/10000)).to_integral_value(rounding=ROUND_CEILING))
    lower=max(1,lower_daily,min_price); upper=min(x.mrp_paise,upper_daily)
    if lower > upper:
        return PricingProposal(status='no_feasible_price',approval_required=False,explanation=['MRP, margin and daily change constraints have no feasible intersection.'])
    reasons=[]; markdown=Decimal(0)
    if x.days_to_expiry is not None and x.days_to_expiry <= 7:
        markdown=Decimal('0.08'); reasons.append('Expiry within seven days; propose an 8% markdown.')
    elif x.forecast_daily_qty > 0 and x.sellable_qty > x.forecast_daily_qty*30:
        markdown=Decimal('0.04'); reasons.append('Stock exceeds 30 days of forecast demand; propose a 4% markdown.')
    elif x.nearby_median_price_paise is not None and x.nearby_median_price_paise<x.current_paise:
        markdown=min(Decimal('0.03'),(current-Decimal(x.nearby_median_price_paise))/current)
        reasons.append('Recent verified nearby exact-SKU median is lower; consider up to 3% competitive markdown.')
    else:
        reasons.append('No expiry, excess-stock or lower verified competitor-price trigger; retain the current price if feasible.')
    desired=int((current*(1-markdown)).to_integral_value(rounding=ROUND_CEILING))
    price=max(lower,min(upper,desired))
    if price != desired: reasons.append('Price adjusted to satisfy margin, MRP and daily-change limits.')
    if price == x.current_paise:
        return PricingProposal(status='no_change',proposed_price_paise=price,approval_required=False,explanation=reasons)
    return PricingProposal(status='approval_required',proposed_price_paise=price,approval_required=True,explanation=reasons)
