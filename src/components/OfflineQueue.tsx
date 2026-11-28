import {Tr} from './PortalLocale';
import {useEffect,useRef,useState} from 'react';
import {Button} from './ui/Button';
import {pending,sync,reconcile,queueEvent,type PendingStock} from '../lib/offlineStock';
export function OfflineQueue({actor,onSynced}:{actor:string;onSynced:()=>Promise<void>}){
  const [items,setItems]=useState<PendingStock[]>([]),[message,setMessage]=useState(''),[busy,setBusy]=useState(false);
  const latest=useRef(onSynced);latest.current=onSynced;
  async function refresh(){try{setItems(await pending(actor))}catch(e){setMessage(e instanceof Error?e.message:'Local storage unavailable')}}
  async function flush(){setBusy(true);try{const n=await sync(actor);if(n){setMessage(n+' operations confirmed by server');await latest.current()}await refresh()}catch(e){setMessage(e instanceof Error?e.message:'Sync unavailable; drafts retained')}finally{setBusy(false)}}
  useEffect(()=>{
    const update=()=>void refresh(),online=()=>void flush();
    update();if(navigator.onLine)online();
    window.addEventListener(queueEvent,update);window.addEventListener('online',online);
    return()=>{window.removeEventListener(queueEvent,update);window.removeEventListener('online',online)};
  },[actor]);
  return <div className="border rounded-lg p-3 space-y-2">
    <h3 className="font-semibold"><Tr>Offline stock operation queue</Tr></h3>
    <p className="text-xs text-slate-600"><Tr>This device stores confirmed drafts until the server validates them. Cached quantities are not live stock. Never promise online availability or sell reserved goods based on offline data.</Tr></p>
    <Button size="sm" variant="secondary" disabled={busy} onClick={()=>void flush()}><Tr>Sync pending operations</Tr></Button>
    {message&&<p role="status" className="text-sm">{message}</p>}
    {!items.length&&<p className="text-xs"><Tr>No local pending operations for this account.</Tr></p>}
    {items.map(e=><div className="border-t pt-2 space-y-1 text-sm" key={e.key}><p>{e.name} · {e.kind} · {e.body.quantity} · {e.state}</p><p className="text-xs">Snapshot version {e.body.expected_version} · {new Date(e.createdAt).toLocaleString()}</p>{e.error&&<p className="text-xs text-amber-700">{e.error}</p>}{e.state==='blocked'&&<Button size="sm" variant="secondary" disabled={busy} onClick={()=>{setBusy(true);void reconcile(actor,e).then(setMessage).then(refresh).catch(x=>setMessage(String(x))).finally(()=>setBusy(false))}}><Tr>Check server record</Tr></Button>}</div>)}
  </div>
}
