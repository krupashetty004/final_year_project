import {live,liveToken,LiveError,type Account} from './liveApi';

export type StockBody={operation_id:string;expected_version:number;quantity:string;batch_code?:string;cost_price_paise?:number;expiry_date?:string|null;expected_unit_price_paise?:number};
export type PendingStock={key:string;actor:string;inventoryId:string;name:string;kind:'receive'|'offline-sale';body:StockBody;createdAt:string;state:'pending'|'blocked';error?:string};
const DB='retail-connect-stock-v1',STORE='operations';
export const queueEvent='rc-stock-queue-changed';
function changed(){window.dispatchEvent(new Event(queueEvent))}
async function open():Promise<IDBDatabase>{
  return new Promise((resolve,reject)=>{
    const req=indexedDB.open(DB,1);
    req.onupgradeneeded=()=>{req.result.createObjectStore(STORE,{keyPath:'key'})};
    req.onsuccess=()=>resolve(req.result);req.onerror=()=>reject(req.error);req.onblocked=()=>reject(Error('Close older Retail Connect tabs'));
  });
}
async function transaction<T>(mode:IDBTransactionMode,fn:(store:IDBObjectStore)=>IDBRequest<T>):Promise<T>{
  const db=await open();
  try{return await new Promise<T>((resolve,reject)=>{
    const tx=db.transaction(STORE,mode),req=fn(tx.objectStore(STORE));
    tx.oncomplete=()=>resolve(req.result);tx.onabort=()=>reject(tx.error||req.error||Error('Local queue transaction aborted'));tx.onerror=()=>reject(tx.error||req.error);
  })}finally{db.close()}
}
export async function pending(actor:string){
  return (await transaction<PendingStock[]>('readonly',s=>s.getAll())).filter(x=>x.actor===actor).sort((a,b)=>a.createdAt.localeCompare(b.createdAt));
}
export async function enqueue(actor:string,inventoryId:string,name:string,kind:PendingStock['kind'],body:StockBody){
  const entry:PendingStock={key:actor+':'+inventoryId,actor,inventoryId,name,kind,body,createdAt:new Date().toISOString(),state:'pending'};
  // A single unresolved operation per SKU per account. Never overwrite an uncertain request.
  await transaction('readwrite',s=>s.add(entry)).catch(e=>{if(e instanceof DOMException&&e.name==='ConstraintError')throw Error('This SKU already has an unresolved local operation. Review the queue first.');throw e});
  changed();return entry;
}
async function updateMatching(entry:PendingStock,error?:string){
  const db=await open();
  try{await new Promise<void>((resolve,reject)=>{
    const tx=db.transaction(STORE,'readwrite'),s=tx.objectStore(STORE),req=s.get(entry.key);
    req.onsuccess=()=>{const current=req.result as PendingStock|undefined;
      if(current?.body.operation_id!==entry.body.operation_id)return;
      if(error===undefined)s.delete(entry.key);else s.put({...current,state:'blocked',error});
    };
    tx.oncomplete=()=>resolve();tx.onabort=()=>reject(tx.error||Error('Queue update aborted'));tx.onerror=()=>reject(tx.error);
  })}finally{db.close()}
  changed();
}
async function remove(entry:PendingStock){await updateMatching(entry)}
async function block(entry:PendingStock,error:string){await updateMatching(entry,error)}
const running=new Map<string,Promise<number>>();
export function sync(actor:string):Promise<number>{
  if(!navigator.onLine)return Promise.resolve(0);
  const existing=running.get(actor);if(existing)return existing;
  const run=async()=>{
    const token=liveToken();if(!token)return 0;
    const me=await live<Account>('/auth/me');
    if(me.id!==actor||me.role!=='owner'||liveToken()!==token)return 0;
    let count=0;
    for(const entry of await pending(actor)){
      if(entry.state==='blocked')continue;
      if(liveToken()!==token||!navigator.onLine)break;
      try{
        await live('/merchant/inventory/'+entry.inventoryId+'/'+entry.kind,'POST',entry.body);
        await remove(entry);count++;
      }catch(e){
        if(e instanceof LiveError&&[400,403,404,409,422].includes(e.status)){
          await block(entry,e.message);
        }else break; // uncertain result: keep original UUID and payload
      }
    }
    return count;
  };
  // Cross-tab serialization where supported; server idempotency is the final guard.
  const promise=(navigator.locks?navigator.locks.request('rc-stock-'+actor,run):run()).finally(()=>running.delete(actor));
  running.set(actor,promise);return promise;
}
export async function reconcile(actor:string,entry:PendingStock){
  if(entry.actor!==actor||!navigator.onLine)throw Error('Reconnect as the original account');
  const token=liveToken(),me=await live<Account>('/auth/me');
  if(me.id!==actor||me.role!=='owner'||liveToken()!==token)throw Error('Original account required');
  const status=await live<{committed:boolean}>('/merchant/inventory/'+entry.inventoryId+'/operations/'+entry.body.operation_id);
  if(status.committed){await remove(entry);return 'Server already committed this operation. Removed from queue.'}
  return 'No matching committed operation found. The original draft stays blocked; verify physical stock and contact administrator before reconciliation.';
}
