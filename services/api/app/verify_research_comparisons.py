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

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',required=True,type=Path);a=p.parse_args()
    agent=recovery();vision=visual()
    report={'scope':'Controlled synthetic tool responses and authored similarity fixtures; no real-world model accuracy, payment or stock mutation',
      'orchestration':agent,'fusion':vision,
      'summary':{mode:{'approval_ready':sum(r['approval_ready'] for r in agent if r['mode']==mode),
        'total_cases':sum(r['mode']==mode for r in agent),'stock_reads':sum(r['stock_reads'] for r in agent if r['mode']==mode)}
        for mode in ('one_shot','bounded_refresh')},
      'fusion_fixture_correct':{mode:sum(r[mode+'_correct'] for r in vision) for mode in ('visual','fusion')}}
    a.output.write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    print('CONTROLLED_RESEARCH_REPORT',json.dumps(report))
if __name__=='__main__':main()
