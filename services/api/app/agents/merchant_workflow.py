"""Read-only merchant intelligence graph using validated deterministic tools.

No data access, price changes or order writes occur in this graph. Caller must
supply authorized snapshots. Recommendations require merchant review.
"""
from decimal import Decimal,ROUND_CEILING
from math import sqrt
from typing import TypedDict,Any
from pydantic import BaseModel,Field,model_validator
from langgraph.graph import StateGraph,START,END
from app.modules.forecasting.live_selection import select_live
from app.modules.pricing.engine import PricingInput,propose

class MerchantSnapshot(BaseModel):
    product_id:str=Field(min_length=1,max_length=100)
    sales:list[float | None]=Field(min_length=1,max_length=365)
    on_hand:Decimal=Field(ge=0,allow_inf_nan=False)
    reserved:Decimal=Field(ge=0,allow_inf_nan=False)
    incoming:Decimal=Field(ge=0,allow_inf_nan=False)
    lead_days:int=Field(ge=1,le=30)
    daily_error_std:Decimal=Field(ge=0,allow_inf_nan=False)
    pack_size:Decimal=Field(gt=0,allow_inf_nan=False)
    cost_paise:int=Field(ge=0)
    current_paise:int=Field(gt=0)
    mrp_paise:int=Field(gt=0)
    min_margin_bps:int=Field(ge=0,le=100000)
    days_to_expiry:int|None=None
    price_already_changed_today:bool=False
    nearby_median_price_paise:int|None=Field(default=None,gt=0)
    @model_validator(mode='after')
    def valid(self):
        import math
        if self.reserved>self.on_hand or self.current_paise>self.mrp_paise: raise ValueError('invalid stock or pricing snapshot')
        if not any(v is not None for v in self.sales) or any(v is not None and (not math.isfinite(v) or v<0) for v in self.sales): raise ValueError('sales must be finite and nonnegative')
        return self

class State(TypedDict,total=False):
    snapshot:dict[str,Any]
    forecast:list[float]
    inventory:dict[str,Any]
    pricing:dict[str,Any]
    trace:list[str]
    approval_required:bool


def inventory_node(state:State):
    s=MerchantSnapshot.model_validate(state['snapshot']); selected=select_live(s.sales,s.lead_days); prediction=selected['forecast_daily']
    safety=Decimal('1.645')*s.daily_error_std*Decimal(str(sqrt(s.lead_days)))
    target=sum((Decimal(str(x)) for x in prediction),Decimal(0))+safety
    net=s.on_hand-s.reserved+s.incoming
    packs=(max(Decimal(0),target-net)/s.pack_size).to_integral_value(rounding=ROUND_CEILING)
    inventory={'product_id':s.product_id,'forecast_model':selected['model'],'model_selection':{k:v for k,v in selected.items() if k!='forecast_daily'},'net_stock':str(net),'safety_stock':str(safety),'reorder_point':str(target),'order_quantity':str(packs*s.pack_size),'low_stock':net<target,'expiry_alert':s.days_to_expiry is not None and s.days_to_expiry<=7,'note':'Provided snapshots are not verified live; no stock mutation.'}
    return {'forecast':prediction,'inventory':inventory,'trace':['inventory:'+selected['model']+'_forecast','inventory:replenishment']}


def pricing_node(state:State):
    s=MerchantSnapshot.model_validate(state['snapshot']); daily=Decimal(str(sum(state['forecast'])/len(state['forecast'])))
    proposal=propose(PricingInput(cost_paise=s.cost_paise,current_paise=s.current_paise,mrp_paise=s.mrp_paise,min_margin_bps=s.min_margin_bps,sellable_qty=s.on_hand-s.reserved,forecast_daily_qty=daily,days_to_expiry=s.days_to_expiry,price_already_changed_today=s.price_already_changed_today,nearby_median_price_paise=s.nearby_median_price_paise))
    return {'pricing':proposal.model_dump(mode='json'),'trace':state['trace']+['pricing:constraint_check','merchant:review'],'approval_required':proposal.approval_required or Decimal(state['inventory']['order_quantity'])>0}


def build_graph():
    graph=StateGraph(State);graph.add_node('inventory',inventory_node);graph.add_node('pricing',pricing_node);graph.add_edge(START,'inventory');graph.add_edge('inventory','pricing');graph.add_edge('pricing',END);return graph.compile()


def analyze(snapshot:MerchantSnapshot):
    return build_graph().invoke({'snapshot':snapshot.model_dump(mode='json')},config={'recursion_limit':6})
