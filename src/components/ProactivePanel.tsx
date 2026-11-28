import {useEffect,useState} from 'react';
import {Button} from './ui/Button';
import {Card,CardHeader,CardContent} from './ui/Card';
import {live,money} from '../lib/liveApi';

type Alert={id:string;inventory_id?:string;order_id?:string;name?:string;kind:string;severity:string;detail:Record<string,unknown>;created_at:string;acknowledged_at:string|null};
type Summary={sales_30d:{sale_rows:number;revenue_paise:number;estimated_gross_profit_paise:number;synthetic_sale_rows:number};checks:{inventory_items:number;checked_items:number;last_check:string|null};unacknowledged_alerts_7d:{kind:string;count:number}[];notice:string};
type Run={id:string;finished_at:string;status:string;counts:Record<string,number>};
export function ProactivePanel({storeId,onStock}:{storeId?:string;onStock?:(id:string)=>void}){
  const [alerts,setAlerts]=useState<Alert[]>([]),[summary,setSummary]=useState<Summary|null>(null),[runs,setRuns]=useState<Run[]>([]),[busy,setBusy]=useState(false),[error,setError]=useState('');
  const base='/intelligence';
  async function work(fn:()=>Promise<void>){if(busy)return;setBusy(true);setError('');try{await fn()}catch(e){setError(e instanceof Error?e.message:'Request failed')}finally{setBusy(false)}}
  async function refresh(){if(storeId){const [a,s]=await Promise.all([live<Alert[]>(base+'/stores/'+storeId+'/alerts'),live<Summary>(base+'/stores/'+storeId+'/summary')]);setAlerts(a);setSummary(s)}else{const [a,r]=await Promise.all([live<Alert[]>(base+'/admin/alerts'),live<Run[]>(base+'/admin/worker-runs')]);setAlerts(a);setRuns(r)}}
  useEffect(()=>{void work(refresh)},[storeId]);
  return <Card><CardHeader><h2 className="font-semibold text-lg">{storeId?'Proactive business intelligence':'Proactive operations monitor'}</h2></CardHeader><CardContent className="space-y-3">
    <Button variant="secondary" disabled={busy} onClick={()=>void work(refresh)}>Refresh intelligence</Button>
    {error&&<p role="alert" className="text-sm text-red-700">{error}</p>}
    {summary&&<div className="space-y-2"><div className="grid sm:grid-cols-2 gap-2"><div className="bg-slate-50 rounded p-3"><p className="text-xs">Recorded revenue · 30 days</p><p className="font-semibold">{money(Number(summary.sales_30d.revenue_paise))}</p></div><div className="bg-slate-50 rounded p-3"><p className="text-xs">Estimated gross profit · 30 days</p><p className="font-semibold">{money(Number(summary.sales_30d.estimated_gross_profit_paise))}</p></div></div><p className="text-xs">{summary.sales_30d.synthetic_sale_rows} of {summary.sales_30d.sale_rows} sale rows synthetic. Checked {summary.checks.checked_items}/{summary.checks.inventory_items} listings. Last check {summary.checks.last_check?new Date(summary.checks.last_check).toLocaleString():'not run'}.</p><p className="text-xs">{summary.notice}</p></div>}
    {!storeId&&<div className="space-y-1"><h3 className="font-medium">Worker history</h3>{!runs.length&&<p className="text-xs">No worker runs recorded. Start the local scheduled worker after migration.</p>}{runs.slice(0,5).map(r=><p key={r.id} className="text-xs">{new Date(r.finished_at).toLocaleString()} · {r.status} · {Object.entries(r.counts).map(([k,v])=>k.replaceAll('_',' ')+': '+v).join(' · ')}</p>)}</div>}
    {!alerts.length&&<p className="text-sm text-slate-600">No recorded alerts. This does not guarantee stock or delivery health; check worker status.</p>}
    {alerts.map(a=><div key={a.id} className="border rounded p-3 space-y-2"><p className="font-medium">{a.kind.replaceAll('_',' ')} · {a.severity}</p><p className="text-xs">{a.name||a.order_id?.slice(0,8)} · {new Date(a.created_at).toLocaleString()}</p><p className="text-sm">{String(a.detail.advice||'Review current stock and reorder threshold.')}</p>{Object.entries(a.detail).filter(([k])=>k!=='advice'&&!k.endsWith('_id')).map(([k,v])=><p key={k} className="text-xs">{k.replaceAll('_',' ')}: {String(v)}</p>)}
      <div className="flex flex-wrap gap-2">{a.inventory_id&&onStock&&<Button size="sm" variant="secondary" onClick={()=>onStock(a.inventory_id!)}>Open inventory review</Button>}
      {a.kind==='pricing_review'&&a.inventory_id&&typeof a.detail.recommendation_id==='string'&&typeof a.detail.inventory_version==='number'&&!a.acknowledged_at&&<>{['approve','reject'].map(decision=><Button key={decision} size="sm" variant="secondary" disabled={busy} onClick={()=>{if(window.confirm('Review current price proposal and '+decision+'? Server will revalidate before any price change.'))void work(async()=>{await live('/merchant/inventory/'+a.inventory_id+'/pricing-decision','POST',{recommendation_id:a.detail.recommendation_id,expected_inventory_version:a.detail.inventory_version,decision});await live(base+'/alerts/'+a.id+'/acknowledge','POST');await refresh()})}}>{decision==='approve'?'Approve proposed price':'Reject price'}</Button>)}</>}
      {!a.acknowledged_at?<Button size="sm" variant="ghost" disabled={busy} onClick={()=>void work(async()=>{await live(base+'/alerts/'+a.id+'/acknowledge','POST');await refresh()})}>Acknowledge</Button>:<span className="text-xs text-slate-500">Acknowledged (not necessarily resolved)</span>}</div></div>)}
  </CardContent></Card>
}
