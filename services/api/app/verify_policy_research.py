"""Offline chronological recommendation and simulated pricing research.

No hosted connection or live price change. Inputs are the tracked synthetic
SQLite sales history and an independently generated pricing simulation.
"""
import argparse
from collections import Counter,defaultdict
from hashlib import file_digest
import json
from math import exp,log
from pathlib import Path
from random import Random
import sqlite3
from statistics import mean
from app.modules.shopping.retrieval_metrics import metrics
from app.modules.pricing.engine import PricingInput,propose
from app.modules.pricing.merchant_live import rounded_price

ROOT=Path(__file__).resolve().parents[3]

def recommendations():
    source=ROOT/'database'/'retail_connect.sqlite'
    with source.open('rb') as f:digest=file_digest(f,'sha256').hexdigest()
    with sqlite3.connect(source.as_uri()+'?mode=ro',uri=True) as db:
        products={r[0]:(r[1],r[2]) for r in db.execute('SELECT id,category,brand FROM products')}
        rows=db.execute("""SELECT customer_id,product_id,substr(sold_at_utc,1,10) AS day
          FROM sales WHERE is_synthetic=1 AND customer_id IS NOT NULL
          ORDER BY day,customer_id,product_id""").fetchall()
    days=sorted({r[2] for r in rows})
    assert len(days)>=20
    cutoff=days[int(len(days)*.8)]
    prior=[r for r in rows if r[2]<cutoff]
    test=[r for r in rows if r[2]>=cutoff]
    assert prior and test and max(r[2] for r in prior)<min(r[2] for r in test)
    # Frozen training counts: 90 days of aggregate popularity, 180 days
    # of prior user affinity, mirroring the live heuristic's windows.
    from datetime import date,timedelta
    end=date.fromisoformat(cutoff)
    pop=Counter(p for c,p,d in prior if d>=(end-timedelta(days=90)).isoformat())
    repeats=defaultdict(Counter);categories=defaultdict(set);brands=defaultdict(set)
    for c,p,d in prior:
        if d<(end-timedelta(days=180)).isoformat():continue
        repeats[c][p]+=1;cat,brand=products[p];categories[c].add(cat);brands[c].add(brand)
    targets=defaultdict(set)
    for c,p,d in test:targets[c,d].add(p)
    # Shared candidate pool of products observed before cutoff. No hindsight
    # availability, price, explicit preferences, addresses or user IDs exported.
    universe=sorted(pop.keys()|{p for counts in repeats.values() for p in counts})
    assert len(universe)>=10
    popularity=sorted(universe,key=lambda p:(-min(pop[p],100)*.0001,p))
    personalized={}
    outcomes={mode:[] for mode in ('popularity','personalized')}
    warm=0;cold=0;unseen=0;all_targets=0
    for (c,d),target in targets.items():
        all_targets+=len(target);unseen+=len(target-set(universe))
        if c not in repeats:cold+=1
        else:warm+=1
        if c not in personalized:
            def score(p):
                cat,brand=products[p]
                return min(pop[p],100)*.0001+(.004 if p in repeats.get(c,{}) else 0)+(.001 if cat in categories.get(c,set()) or brand in brands.get(c,set()) else 0)
            personalized[c]=sorted(universe,key=lambda p:(-score(p),p))
        for mode,ranking in [('popularity',popularity),('personalized',personalized[c])]:
            outcomes[mode].append(metrics(ranking,target,10))
    assert warm+cold==len(targets)
    return {'scope':'Tracked synthetic observed purchases, frozen chronological history; not independent real preferences or live recommendation availability',
        'source_sha256':digest,'first_day':days[0],'heldout_start':cutoff,'last_day':days[-1],
        'train_rows':len(prior),'test_rows':len(test),'candidate_products':len(universe),
        'customer_day_targets':len(targets),'warm_targets':warm,'cold_targets':cold,
        'unseen_relevant_products':unseen,'total_relevant_products':all_targets,
        'mean_at_10':{m:{k:mean(r[k] for r in values) for k in values[0]} for m,values in outcomes.items()},
        'limitations':['Static historical candidate pool; no point-in-time stock, delivery or price filters','Same fixed training cutoff for every held-out day','Synthetic purchase generator may not encode individual preference','Observed purchase is an implicit relevance label, not a preference ground truth','No real customer identities exported']}

def pricing(seed=20261128):
    rng=Random(seed)
    # Simulate independently stocked perishable packaged SKUs. Learn log
    # demand response from randomized historical observations before test.
    series=[];train=[]
    for sku in range(80):
        mrp=rng.randrange(80,241)*100
        ref=round(mrp*.90/100)*100
        cost=round(mrp*rng.uniform(.50,.68)/100)*100
        base=rng.uniform(2,12);elasticity=rng.uniform(-2.4,-.4)
        s={'sku':sku,'mrp':mrp,'ref':ref,'cost':cost,'base':base,'elasticity':elasticity}
        series.append(s)
        for day in range(90):
            p=ref*rng.uniform(.90,1.10)
            y=log(base)+elasticity*log(p/ref)+rng.gauss(0,.18)
            train.append((sku,log(p/ref),y))
    # Fixed-effect pooled log-linear OLS. No test prices or shocks enter fit.
    groups=defaultdict(list)
    for sku,x,y in train:groups[sku].append((x,y))
    centers={sku:(mean(x for x,y in rows),mean(y for x,y in rows)) for sku,rows in groups.items()}
    numerator=sum((x-centers[sku][0])*(y-centers[sku][1]) for sku,x,y in train)
    denominator=sum((x-centers[sku][0])**2 for sku,x,y in train)
    beta=max(-4.,min(0.,numerator/denominator))
    intercept={sku:y-beta*x for sku,(x,y) in centers.items()}
    totals={m:Counter() for m in ('fixed','rule','learned')}
    episodes=0
    for s in series:
        for episode in range(5):
            life=rng.randrange(3,13)
            opening=max(1,round(s['base']*life*rng.uniform(.8,1.8)))
            shocks=[rng.gauss(0,.18) for _ in range(life)]
            episodes+=1
            for policy,out in totals.items():
                stock=opening;current=s['ref'];revenue=0;sold=0
                forecast=exp(intercept[s['sku']])
                for index,shock in enumerate(shocks):
                    days=life-index
                    floor=max((current*9+9)//10,(s['cost']*11000+9999)//10000)
                    ceiling=min(s['mrp'],current*11//10)
                    candidates=list(range((floor+99)//100*100,ceiling//100*100+1,100))
                    if policy=='learned':assert candidates
                    chosen=current
                    if stock and policy=='rule':
                        proposal=propose(PricingInput(cost_paise=s['cost'],current_paise=current,mrp_paise=s['mrp'],min_margin_bps=1000,
                           sellable_qty=stock,forecast_daily_qty=forecast,days_to_expiry=days)).model_dump()
                        chosen=rounded_price({'selling_price_paise':current,'cost_price_paise':s['cost'],'min_margin_bps':1000,'mrp_paise':s['mrp']},proposal) or current
                    elif stock and policy=='learned':
                        # Expected horizon gross revenue with no replenishment,
                        # assuming the same price across remaining days. Opening
                        # cost is sunk; no test demand/shock is used in decision.
                        def value(p):
                            expected=min(stock,days*exp(intercept[s['sku']]+beta*log(p/s['ref'])))
                            return p*expected
                        chosen=max(candidates,key=lambda p:(value(p),-abs(p-current),-p))
                    violation=not(floor<=chosen<=ceiling and (policy=='rule' or chosen%100==0))
                    out['exact_paise_decisions']+=int(chosen%100!=0)
                    out['constraint_violations']+=int(violation)
                    assert not violation
                    out['price_changes']+=int(chosen!=current)
                    current=chosen
                    demand=max(0,round(s['base']*exp(s['elasticity']*log(current/s['ref'])+shock)))
                    amount=min(stock,demand)
                    stock-=amount;sold+=amount;revenue+=amount*current
                    out['unserved_units']+=demand-amount
                    out['demand_units']+=demand
                    out['decision_days']+=1
                assert sold+stock==opening
                out['opening_units']+=opening;out['sold_units']+=sold;out['expired_units']+=stock
                out['revenue_paise']+=revenue
                out['purchase_cost_paise']+=opening*s['cost']
                out['expired_cost_paise']+=stock*s['cost']
                out['contribution_after_expiry_paise']+=revenue-opening*s['cost']
    for m,v in totals.items():
        assert v['opening_units']==v['sold_units']+v['expired_units'] and not v['constraint_violations']
    return {'scope':'Synthetic counterfactual policy simulation only, not actual profit or causal retail elasticity',
        'seed':seed,'training_observations':len(train),'training_days_per_sku':90,'skus':len(series),'heldout_episodes':episodes,
        'pooled_log_price_coefficient':beta,'policies':{m:{**dict(v),'sell_through':v['sold_units']/v['opening_units'],
          'demand_fill_rate':v['sold_units']/v['demand_units'] if v['demand_units'] else None} for m,v in totals.items()},
        'limitations':['Independent test episodes use identical opening stocks, lifetimes and random shocks across policies; demand differs by price','Simulated demand function and randomized uncensored training; not actual sales, no causality claim','One daily price decision, MRP, 10% cap and 10% markup enforced; fixed/learned whole rupees, rule allows exact paise to preserve direction. All simulated proposals assumed approved','Single batch expires after final day, no replenishment, overhead, delivery or competitor response','No live model promotion or automatic price changes']}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    report={'recommendations':recommendations(),'pricing':pricing()}
    with a.output.open('x',encoding='utf-8') as f:json.dump(report,f,indent=2)
    print('POLICY_RESEARCH_REPORT',json.dumps(report))
if __name__=='__main__':main()
