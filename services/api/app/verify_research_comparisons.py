"""Actual LangGraph/OR-Tools and fusion comparison with controlled artificial inputs.

No hosted database, external calls, or inferred model accuracy. Simulated tool
responses isolate recovery behavior; visual scores are authored fixtures, not
CLIP inference or a retail accuracy benchmark.
"""
import json
import argparse
from pathlib import Path
from time import monotonic
from unittest.mock import patch
from app.agents import live_coordinator as graph
from app.modules.shopping.basket import Offer
from app.modules.inventory.vision_matching import Feature,fuse

PID='00000000-0000-0000-0000-000000000001'
SID='fixture-store'
FACTS={(SID,PID):{'inventory_id':'fixture-stock','store_name':'Fixture','distance_km':0,'unit_price_paise':9000}}
OFFER=Offer(store_id=SID,product_id=PID,unit_type='kg',available_milli=3000,unit_price_paise=9000,delivery_paise=2000,eta_minutes=10)

def recovery():
    # One-shot baseline uses the same graph and solver, but disables the
    # bounded refresh; both modes keep all safety/approval gates.
    cases=[('stable',[True],12000,False),('transient_stock',[False,True],12000,False),
      ('permanent_stock',[False,False],12000,False),('over_budget',[True,True],10000,False),
      ('ambiguous',[],12000,True)]
    rows=[]
    for mode,refresh in [('one_shot',False),('bounded_refresh',True)]:
        for case,availability,budget,ambiguous in cases:
            reads=[]
            def tool(*args):
                reads.append(1)
                available=availability[min(len(reads)-1,len(availability)-1)]
                return ([OFFER],FACTS) if available else ([],{})
            params={'text':'rice'} if ambiguous else {'items':[{'product_id':PID,'quantity_milli':1000,'unit_type':'kg'}]}
            req=graph.LiveRequest(latitude=12,longitude=77,budget_paise=budget,**params)
            start=monotonic()
            with patch.object(graph,'offers',tool):
                result=graph.build_live_graph(None,None,req,allow_refresh=refresh).invoke({},config={'recursion_limit':16})
            success=result['status']=='customer_approval_required'
            if success:
                assert result['basket']['total_paise']<=budget
                assert result['checkout_items']==[{'inventory_id':'fixture-stock','quantity':'1','expected_unit_price_paise':9000}]
            else:assert not result.get('checkout_items')
            assert len(reads)<=2 and (not ambiguous or not reads)
            rows.append({'mode':mode,'case':case,'status':result['status'],'approval_ready':success,
                         'stock_reads':len(reads),'tool_calls':len(result.get('tool_calls',[])),
                         'elapsed_ms':round((monotonic()-start)*1000,3)})
    assert [r['approval_ready'] for r in rows if r['case']=='transient_stock']==[False,True]
    assert all(r['status']=='clarification' for r in rows if r['case']=='ambiguous')
    assert not any(r['approval_ready'] for r in rows if r['case'] in ('permanent_stock','over_budget'))
    return rows

def visual():
    catalogue=[{'id':'rice','name':'Rice','brand':'Farm','aliases':'1kg','barcode':'111','unit_type':'kg','inventory_id':'i'},
       {'id':'oil','name':'Oil','brand':'Farm','aliases':'1l','barcode':'222','unit_type':'l','inventory_id':'j'}]
    # Scores deliberately controlled for tie, wrong visual ranking, clean
    # evidence and unknowns. Never treat these as measured visual similarity.
    fixtures=[('clear_rice','rice','Rice Farm 1kg',[],{'rice':.95,'oil':.10}),
      ('ambiguous_visual','oil','Oil Farm 1l',[],{'rice':.86,'oil':.85}),
      ('barcode_override','rice','', ['111'],{'rice':.4,'oil':.9}),
      ('unrelated',None,'Unrelated',[],{'rice':.25,'oil':.20}),
      ('strong_unknown',None,'Unrelated',[],{'rice':.91,'oil':.20})]
    rows=[]
    for name,truth,ocr,codes,scores in fixtures:
        ordered=sorted(scores,key=lambda key:(-scores[key],key))
        visual_top=ordered[0] if scores[ordered[0]]>=.55 and scores[ordered[0]]-scores[ordered[1]]>=.08 else None
        result=fuse(catalogue,Feature(bbox=[0,0,1,1],ocr_text=ocr,barcodes=codes),scores)
        fused_top=None if result['unknown'] else result['candidates'][0]['product_id']
        assert result['requires_merchant_confirmation']
        rows.append({'case':name,'fixture_truth':truth,'visual_only':visual_top,'fusion':fused_top,
                     'visual_correct':visual_top==truth,'fusion_correct':fused_top==truth})
    assert next(r for r in rows if r['case']=='barcode_override')['fusion']=='rice'
    return rows

def regional_intent():
    from app.modules.language import intent
    from decimal import Decimal
    import re
    # Compare identical parser with English-only lexicon versus actual
    # multilingual lexicon. Authored text cases, not speech or unseen corpus.
    cases=[
      ('en','two kg rice','rice','2','kg'),('en','1 l milk','milk','1','l'),
      ('kn','ಎರಡು ಕೆಜಿ ಅಕ್ಕಿ ಬೇಕು','rice','2','kg'),
      ('kn','ಒಂದು ಲೀಟರ್ ಎಣ್ಣೆ','oil','1','l'),
      ('hi','दो किलो चावल चाहिए','rice','2','kg'),
      ('hi','एक लीटर दूध','milk','1','l'),
      ('te','రెండు కిలో బియ్యం కావాలి','rice','2','kg'),
      ('te','ఒకటి లీటర్ నూనె','oil','1','l'),
      ('kn','eradu kg rice beku','rice','2','kg'),
      ('hi','one kg atta chahiye','wheat flour','1','kg'),
      ('en','.5 kg rice',None,None,None),
      ('en','1/2 kg rice',None,None,None),
      ('en','2 kg unknown',None,None,None),
      ('en','2 kg rice and milk',None,None,None)]
    english_names={key:key for key in intent.ALIASES}
    english_numbers={k:v for k,v in intent.NUMBERS.items() if k in
       ('one','two','three','four','five','six','seven','eight','nine','ten','half')}
    english_units={k:v for k,v in intent.UNITS.items() if k in
       ('kg','kgs','kilo','kilos','kilogram','kilograms','g','gram','grams','l','litre','litres','liter','liters','ml','millilitre','millilitres','packet','packets','pcs','piece','pieces','pack','packs')}
    english_connectors=tuple(x for x in intent.CONNECTORS if x in
       ('i','need','want','please','buy','get','me','give','and','with','for','under','within','budget','only','of'))
    from contextlib import nullcontext
    from unittest.mock import patch
    results=[]
    for mode in ('english_only','regional_aliases'):
        context=patch.multiple(intent,ALIAS_MAP=english_names,NUMBERS=english_numbers,
          UNITS=english_units,CONNECTORS=english_connectors,
          NUMBER=r'(?:\d+(?:\.\d+)?|'+intent.alternatives(english_numbers)+')',
          UNIT=r'(?:'+intent.alternatives(english_units)+')',
          NAME=r'(?:'+intent.alternatives(english_names)+')') if mode=='english_only' else nullcontext()
        with context:
            for lang,phrase,product,qty,unit in cases:
                start=monotonic()
                parsed=intent.parse(phrase,lang)
                correct=(parsed.action=='clarification') if product is None else (
                    parsed.action=='shopping' and len(parsed.items)==1 and
                    (parsed.items[0].product,parsed.items[0].quantity,parsed.items[0].unit)==(product,Decimal(qty),unit))
                results.append({'mode':mode,'language':lang,'text':phrase,'expected_clarification':product is None,
                    'correct':correct,'action':parsed.action,'elapsed_ms':round((monotonic()-start)*1000,3)})
    assert all(r['action']=='clarification' for r in results if r['expected_clarification'])
    return {'scope':'Authored multilingual text fixture, English-only lexicon ablation; no ASR or independent language accuracy',
      'rows':results,'summary':{mode:{'correct':sum(r['correct'] for r in results if r['mode']==mode),
         'total':len(cases)} for mode in ('english_only','regional_aliases')}}

def dispatch_comparison():
    from random import Random
    from app.modules.delivery.dispatch import rank_routes
    from app.modules.shopping.snapshot import distance_km
    rng=Random(17)
    rows=[]
    # Same eligible shortlist and same routing solver for both policies.
    # Actual ranking code uses its explicitly labelled straight-line fallback.
    for i in range(24):
        stores=[{'id':f's{j}','latitude':12+rng.uniform(-.02,.02),'longitude':77+rng.uniform(-.02,.02)} for j in range(3)]
        riders=[{'user_id':f'r{j}','latitude':12+rng.uniform(-.02,.02),'longitude':77+rng.uniform(-.02,.02),
                 'recent_assignments':rng.randrange(0,6)} for j in range(5)]
        dest={'latitude':12+rng.uniform(-.02,.02),'longitude':77+rng.uniform(-.02,.02)}
        nearest=min(riders,key=lambda r:(min(distance_km(r['latitude'],r['longitude'],s['latitude'],s['longitude']) for s in stores),r['user_id']))
        start=monotonic()
        ranked=rank_routes(riders,stores,dest,'')
        assert len(ranked)==5
        first=next(r for r in ranked if r[2]==nearest['user_id'])
        best=ranked[0]
        for item in (first,best):
            assert item[-1]['distance_type']=='straight_line'
            assert {s['id'] for s in item[-1]['stops']}=={'rider','customer',*(s['id'] for s in stores)}
        assert best[0]<=first[0]
        rows.append({'case':i,'nearest_score':first[0],'optimized_score':best[0],
           'nearest_minutes':first[-1]['estimated_travel_and_wait_minutes'],
           'optimized_minutes':best[-1]['estimated_travel_and_wait_minutes'],
           'nearest_km':first[1],'optimized_km':best[1],'changed_rider':first[2]!=best[2],
           'evaluation_ms':round((monotonic()-start)*1000,3)})
    from statistics import mean
    return {'scope':'Actual dispatch ranking on synthetic coordinates, straight-line fallback, not road or measured ETA; score includes workload penalty',
      'rows':rows,'summary':{'cases':len(rows),'changed_rider':sum(r['changed_rider'] for r in rows),
      **{key:mean(r[key] for r in rows) for key in ('nearest_score','optimized_score','nearest_minutes','optimized_minutes','nearest_km','optimized_km')}}}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',required=True,type=Path);a=p.parse_args()
    agent=recovery();vision=visual()
    report={'scope':'Controlled synthetic tool responses and authored similarity fixtures; no real-world model accuracy, payment or stock mutation',
      'orchestration':agent,'fusion':vision,'regional_intent':regional_intent(),'dispatch':dispatch_comparison(),
      'summary':{mode:{'approval_ready':sum(r['approval_ready'] for r in agent if r['mode']==mode),
        'total_cases':sum(r['mode']==mode for r in agent),'stock_reads':sum(r['stock_reads'] for r in agent if r['mode']==mode)}
        for mode in ('one_shot','bounded_refresh')},
      'fusion_fixture_correct':{mode:sum(r[mode+'_correct'] for r in vision) for mode in ('visual','fusion')}}
    a.output.write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    print('CONTROLLED_RESEARCH_REPORT',json.dumps(report))
if __name__=='__main__':main()
