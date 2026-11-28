"""Budget-aware multi-store allocation; offers are snapshots, never reservations."""
from typing import Literal
from pydantic import BaseModel, Field, model_validator
from ortools.sat.python import cp_model

class BasketItem(BaseModel):
    product_id: str = Field(min_length=1,max_length=100)
    quantity_milli: int = Field(gt=0,le=1_000_000)
    unit_type: str = Field(min_length=1,max_length=16)

class Offer(BaseModel):
    store_id: str = Field(min_length=1,max_length=100)
    product_id: str = Field(min_length=1,max_length=100)
    unit_type: str = Field(min_length=1,max_length=16)
    available_milli: int = Field(ge=0,le=1000000000)
    unit_price_paise: int = Field(gt=0,le=100000000)
    delivery_paise: int = Field(ge=0,le=100000000)
    eta_minutes: int = Field(ge=0,le=10000)

class BasketRequest(BaseModel):
    items: list[BasketItem] = Field(min_length=1,max_length=30)
    offers: list[Offer] = Field(max_length=1000)
    budget_paise: int | None = Field(default=None,gt=0)
    strategy: Literal['cheapest','fastest','balanced','single_store']='cheapest'
    @model_validator(mode='after')
    def validate_unique(self):
        if len({x.product_id for x in self.items}) != len(self.items): raise ValueError('merge duplicate products before optimization')
        if len({(x.store_id,x.product_id) for x in self.offers}) != len(self.offers): raise ValueError('duplicate store-product offers')
        store_facts={}
        for x in self.offers:
            facts=(x.delivery_paise,x.eta_minutes)
            if x.store_id in store_facts and store_facts[x.store_id]!=facts: raise ValueError('inconsistent store delivery details')
            store_facts[x.store_id]=facts
        return self


def optimize_basket(request: BasketRequest):
    model=cp_model.CpModel(); offers=request.offers
    item_by_id={i.product_id:i for i in request.items}
    candidates=[]
    for o in offers:
        i=item_by_id.get(o.product_id)
        if i and o.unit_type==i.unit_type and o.available_milli>=i.quantity_milli:
            cost=(o.unit_price_paise*i.quantity_milli+999)//1000
            candidates.append((o,cost,model.NewBoolVar(f'x{len(candidates)}')))
    for item in request.items:
        choices=[var for offer,_,var in candidates if offer.product_id==item.product_id]
        if not choices: return {'status':'unavailable','missing_product_id':item.product_id}
        model.Add(sum(choices)==1)
    stores={o.store_id for o,_,_ in candidates}; active={s:model.NewBoolVar(f'store_{i}') for i,s in enumerate(sorted(stores))}
    for s in stores:
        variables=[v for o,_,v in candidates if o.store_id==s]
        for v in variables: model.Add(v<=active[s])
        model.Add(active[s]<=sum(variables))
    store_info={o.store_id:(o.delivery_paise,o.eta_minutes) for o,_,_ in candidates}
    product_cost=sum(c*v for _,c,v in candidates)
    delivery_cost=sum(store_info[s][0]*active[s] for s in stores)
    total=product_cost+delivery_cost
    if request.budget_paise is not None: model.Add(total<=request.budget_paise)
    # Dispatch accepts at most ten mandatory store pickups.
    model.Add(sum(active.values())<=10)
    if request.strategy=='single_store': model.Add(sum(active.values())==1)
    eta=model.NewIntVar(0,10000,'eta')
    model.AddMaxEquality(eta,[store_info[s][1]*active[s] for s in stores])
    # Fastest is solved lexicographically: ETA first, then cost.
    if request.strategy=='fastest': model.Minimize(eta)
    elif request.strategy=='balanced': model.Minimize(total+eta*100+sum(active.values())*500)
    else: model.Minimize(total)
    solver=cp_model.CpSolver(); solver.parameters.max_time_in_seconds=5; solver.parameters.num_search_workers=1
    status=solver.Solve(model)
    if status not in (cp_model.OPTIMAL,cp_model.FEASIBLE): return {'status':'infeasible' if status==cp_model.INFEASIBLE else 'solver_timeout'}
    if request.strategy=='fastest':
        if status != cp_model.OPTIMAL: return {'status':'solver_timeout'}
        model.Add(eta==solver.Value(eta)); model.Minimize(total); status=solver.Solve(model)
        if status not in (cp_model.OPTIMAL,cp_model.FEASIBLE): return {'status':'solver_timeout'}
    selected=[{'store_id':o.store_id,'product_id':o.product_id,'unit_type':o.unit_type,'quantity_milli':item_by_id[o.product_id].quantity_milli,'price_paise':cost} for o,cost,v in candidates if solver.Value(v)]
    return {'status':'optimal' if status==cp_model.OPTIMAL else 'feasible','items':selected,'stores':sorted(s for s in stores if solver.Value(active[s])),'total_paise':solver.Value(total),'delivery_paise':solver.Value(delivery_cost),'estimated_eta_minutes':solver.Value(eta),'notice':'Synthetic snapshot estimate; revalidate current prices and stock before checkout; not a reservation.'}
