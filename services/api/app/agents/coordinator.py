"""Read-only LangGraph shopping proposal. No order, reservation or price mutation."""
from typing import TypedDict, Any, Literal
from decimal import Decimal
from pydantic import BaseModel,Field
from langgraph.graph import StateGraph,START,END
from app.modules.language.intent import parse
from app.modules.shopping.basket import BasketItem,BasketRequest,Offer,optimize_basket
from app.modules.delivery.allocation import Rider,rank

class ProposalRequest(BaseModel):
    text:str = Field(min_length=1,max_length=2000)
    language:Literal['en','kn','hi','te']='en'
    product_bindings:dict[str,str]
    offers:list[Offer]=Field(max_length=1000)
    riders:list[Rider]=Field(default_factory=list,max_length=100)
    pickup_lat:float = Field(ge=-90,le=90,allow_inf_nan=False)
    pickup_lon:float = Field(ge=-180,le=180,allow_inf_nan=False)
    load_kg:float = Field(gt=0,le=1000,allow_inf_nan=False)

class State(TypedDict,total=False):
    request:dict[str,Any]
    intent:dict[str,Any]
    basket:dict[str,Any]
    delivery:dict[str,Any]
    status:str
    trace:list[str]
    message:str


def language_node(state:State):
    request=ProposalRequest.model_validate(state['request']); result=parse(request.text,request.language)
    return {'intent':result.model_dump(mode='json'),'status':'clarification' if result.clarification else 'parsed','trace':['language:structured_text']}


def language_route(state:State): return 'end' if state['status']=='clarification' else 'shopping'


def shopping_node(state:State):
    req=ProposalRequest.model_validate(state['request']); missing=[]; items=[]
    for entry in state['intent']['items']:
        pid=req.product_bindings.get(entry['product'])
        if not pid: missing.append(entry['product']); continue
        quantity=Decimal(entry['quantity']); scaled=quantity*1000
        if scaled != scaled.to_integral_value() or (entry['unit']=='pcs' and quantity != quantity.to_integral_value()):
            return {'status':'clarification','message':'Quantity must use at most three decimals and whole pieces.','trace':state['trace']+['shopping:invalid_quantity']}
        qty=int(scaled)
        items.append(BasketItem(product_id=pid,quantity_milli=qty,unit_type=entry['unit']))
    if missing: return {'status':'clarification','message':'Choose an exact catalogue product for: '+', '.join(missing),'trace':state['trace']+['shopping:binding_required']}
    proposal=optimize_basket(BasketRequest(items=items,offers=req.offers,budget_paise=state['intent']['budget_paise']))
    good=proposal['status'] in ('optimal','feasible')
    return {'basket':proposal,'status':'basket_ready' if good else 'unavailable','trace':state['trace']+['inventory:verify_snapshot','shopping:optimize']}


def shopping_route(state:State): return 'delivery' if state['status']=='basket_ready' else 'end'


def delivery_node(state:State):
    req=ProposalRequest.model_validate(state['request']); result=rank(req.riders,req.pickup_lat,req.pickup_lon,req.load_kg)
    if not result['candidates']:
        return {'delivery':result,'status':'delivery_unavailable','message':'No eligible delivery partner in the supplied snapshot.','trace':state['trace']+['delivery:no_eligible_partner']}
    return {'delivery':result,'status':'customer_approval_required','message':'Review the proposal; stock, prices and delivery are not reserved or verified live.', 'trace':state['trace']+['delivery:estimate','approval:required']}


def build_graph():
    graph=StateGraph(State); graph.add_node('language',language_node); graph.add_node('shopping',shopping_node); graph.add_node('delivery',delivery_node)
    graph.add_edge(START,'language'); graph.add_conditional_edges('language',language_route,{'end':END,'shopping':'shopping'}); graph.add_conditional_edges('shopping',shopping_route,{'end':END,'delivery':'delivery'}); graph.add_edge('delivery',END)
    return graph.compile()


def propose(request:ProposalRequest):
    return build_graph().invoke({'request':request.model_dump(mode='json')},config={'recursion_limit':8})
