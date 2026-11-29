"""Live five-agent shopping proposal. Each graph node uses a narrow tool.

The user never supplies prices, stock, store verification or rider availability.
No LLM-generated SQL, stock reservation or automatic substitutions.
"""
from decimal import Decimal
from time import monotonic
from .intent_draft import draft_intent,DraftUnavailable
from .basket_guard import checked_basket
from typing import Any, Literal, TypedDict
from uuid import UUID
from pydantic import BaseModel, Field, model_validator
from langgraph.graph import StateGraph, START, END
from sqlalchemy import text
from app.modules.language.intent import parse,ALIASES
from app.modules.shopping.basket import BasketItem,BasketRequest,optimize_basket
from app.modules.shopping.live import matching_products,offers

class LiveRequest(BaseModel):
    allow_local_llm:bool=False
    text:str|None=Field(default=None,min_length=1,max_length=2000)
    language:Literal['en','kn','hi','te']='en'
    items:list[BasketItem]=Field(default_factory=list,max_length=30)
    product_bindings:dict[str,UUID]=Field(default_factory=dict,max_length=30)
    latitude:float=Field(ge=-90,le=90,allow_inf_nan=False)
    longitude:float=Field(ge=-180,le=180,allow_inf_nan=False)
    budget_paise:int|None=Field(default=None,gt=0,le=100000000)
    strategy:Literal['cheapest','fastest','balanced','single_store']='cheapest'
    store_id:UUID|None=None
    @model_validator(mode='after')
    def valid(self):
        if bool(self.text)==bool(self.items): raise ValueError('Provide either shopping text or exact items')
        if len({i.product_id for i in self.items})!=len(self.items): raise ValueError('Merge duplicate products')
        for i in self.items:
            UUID(i.product_id)
            if i.unit_type not in ('kg','g','l','ml','pcs','pack'): raise ValueError('Unsupported unit')
            if i.unit_type in ('pcs','pack') and i.quantity_milli%1000: raise ValueError('Whole packages required')
        return self

class State(TypedDict,total=False):
    status:str
    trace:list[str]
    intent:dict[str,Any]
    requested:list[dict[str,Any]]
    choices:dict[str,Any]
    basket:dict[str,Any]
    delivery:dict[str,Any]
    checkout_items:list[dict[str,Any]]
    message:str
    budget_paise:int|None
    refresh_count:int
    tool_calls:list[dict[str,Any]]
    intent_draft:dict[str,Any]

def build_live_graph(db,customer_id,request,*,allow_refresh=True):
    # Data is kept inside the request-scoped closure, not in a shared agent cache.
    selected_offers=[]; facts={}
    def language(s):
        if request.items:
            return {'requested':[x.model_dump() for x in request.items],'status':'parsed',
                'budget_paise':request.budget_paise,'trace':['language:explicit_catalogue_items']}
        try: intent=parse(request.text,request.language)
        except ValueError:
            return {'status':'clarification','message':'Please provide valid quantities and units.',
                'trace':['language:invalid_input']}
        budgets=[b for b in (intent.budget_paise,request.budget_paise) if b is not None]
        result={'intent':intent.model_dump(mode='json'),'status':'clarification' if intent.clarification else 'parsed',
            'budget_paise':min(budgets) if budgets else None,'trace':['language:structured_text']}
        if intent.clarification and request.allow_local_llm:
            try:
                result['intent_draft']=draft_intent(request.text,request.language)
                result['trace'].append('language:local_llm_draft_review_required')
                result['message']='Review the suggested rewrite against your original request. It is not an approved intent.'
            except DraftUnavailable:
                result['trace'].append('language:deterministic_clarification_fallback')
        return result

    def shopping(s):
        if request.items: return {'status':'resolved','trace':s['trace']+['shopping:exact_products']}
        items=[]; choices={}
        for entry in s['intent']['items']:
            canonical=entry['product']; unit=entry['unit']; quantity=Decimal(entry['quantity'])*1000
            if quantity!=quantity.to_integral_value() or (unit in ('pcs','pack') and quantity%1000):
                return {'status':'clarification','message':'Use whole pieces and at most three decimal places.',
                    'trace':s['trace']+['shopping:invalid_quantity']}
            matches=matching_products(db,customer_id,canonical,ALIASES.get(canonical,[]),unit)
            supplied=request.product_bindings.get(canonical)
            allowed={p['id']:p for p in matches}
            if supplied is not None and str(supplied) in allowed: pid=str(supplied)
            else:
                # Even a single lexical result needs explicit SKU approval.
                choices[canonical]=matches; continue
            items.append(BasketItem(product_id=pid,quantity_milli=int(quantity),unit_type=unit).model_dump())
        if choices: return {'status':'clarification','choices':choices,
            'message':'Select an exact product for each unresolved item; no automatic substitution.',
            'trace':s['trace']+['shopping:catalogue_choices']}
        if len({i['product_id'] for i in items})!=len(items):
            return {'status':'clarification','message':'Merge repeated catalogue products.','trace':s['trace']+['shopping:duplicate']}
        return {'requested':items,'status':'resolved','trace':s['trace']+['shopping:catalogue_grounding']}

    def inventory(s):
        nonlocal selected_offers,facts
        try:
            selected_offers,facts=offers(db,[i['product_id'] for i in s['requested']],request.latitude,request.longitude)
            if request.store_id is not None:
                selected_offers=[offer for offer in selected_offers if offer.store_id==str(request.store_id)]
        except ValueError as e:
            return {'status':'clarification','message':str(e),'trace':s['trace']+['inventory:limit']}
        return {'status':'stock_checked','trace':s['trace']+['inventory:live_unexpired_stock']}

    def pricing(s):
        proposal=optimize_basket(BasketRequest(items=[BasketItem.model_validate(i) for i in s['requested']],
            offers=selected_offers,budget_paise=s['budget_paise'],strategy=request.strategy))
        good=proposal['status'] in ('optimal','feasible')
        proposal['notice']='Live PostgreSQL snapshot; prices and stock must be revalidated at checkout.'
        lines=[]
        if good:
            try:
                proposal,lines=checked_basket(proposal,s['requested'],selected_offers,facts,s['budget_paise'],request.strategy)
            except ValueError:
                return {'basket':{'status':'invalid_evidence'},'checkout_items':[],'status':'unavailable',
                    'message':'Basket could not be verified against live offers. Refresh or review your request.',
                    'trace':s['trace']+['pricing:evidence_rejected']}
        return {'basket':proposal,'checkout_items':lines,'status':'basket_ready' if good else 'unavailable',
            'trace':s['trace']+['pricing:approved_live_prices','shopping:ortools_optimization']}

    def delivery(s):
        return {'status':'customer_approval_required','delivery':{
            'fee_paise':s['basket']['delivery_paise'],
            'estimated_eta_minutes':s['basket']['estimated_eta_minutes'],
            'basis':'Per-store straight-line demo tariff; ETA is max store estimate, not a multi-stop road ETA',
            'assignment':'Not assigned until merchant preparation and operator-confirmed parcel weight'},
            'message':'Review the selected products, current price and estimated charges before checkout.',
            'trace':s['trace']+['delivery:estimated_fee','approval:customer_required']}

    def refresh(s):
        return {'refresh_count':s.get('refresh_count',0)+1,
            'trace':s['trace']+['coordinator:refresh_same_constraints']}

    def instrument(name,fn):
        def call(state):
            started=monotonic()
            result=fn(state)
            result['tool_calls']=state.get('tool_calls',[])+[{'tool_name':name,
                'outcome':result.get('status','refreshed'),'duration_ms':max(0,round((monotonic()-started)*1000))}]
            return result
        return call

    def after_pricing(s):
        if s['status']=='basket_ready':return 'delivery'
        if allow_refresh and not s.get('refresh_count') and s.get('basket',{}).get('status') in ('unavailable','infeasible','solver_timeout','invalid_evidence'):
            return 'refresh'
        return 'stop'

    g=StateGraph(State)
    for name,fn in [('language',language),('shopping',shopping),('inventory',inventory),('pricing',pricing),('delivery',delivery),('refresh',refresh)]:
        g.add_node(name,instrument(name,fn))
    g.add_edge(START,'language')
    for node,status,target in [('language','parsed','shopping'),('shopping','resolved','inventory'),('inventory','stock_checked','pricing')]:
        g.add_conditional_edges(node,lambda s,expected=status: 'continue' if s['status']==expected else 'stop',
            {'continue':target,'stop':END})
    g.add_conditional_edges('pricing',after_pricing,{'delivery':'delivery','refresh':'refresh','stop':END})
    g.add_edge('refresh','inventory')
    g.add_edge('delivery',END)
    return g.compile()

def propose_live(db,customer_id,request):
    return build_live_graph(db,customer_id,request).invoke({},config={'recursion_limit':16})
