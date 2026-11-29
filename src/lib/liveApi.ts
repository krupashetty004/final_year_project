// Separate from the Express/SQLite preview token and API contract.
const base = import.meta.env.VITE_LIVE_API_BASE_URL || '/live-api/v1';
export const catalogueImageUrl=(path:string|undefined|null)=>path?.startsWith('/catalogue/images/')?base+path:undefined;
const key = 'rc_live_token';
export const liveToken = () => sessionStorage.getItem(key);
export const setLiveToken = (value: string | null) => value ? sessionStorage.setItem(key,value) : sessionStorage.removeItem(key);
export class LiveError extends Error {
  constructor(public status: number, message: string) { super(message); }
}
export async function live<T>(path: string, method = 'GET', body?: unknown): Promise<T> {
  const headers = new Headers({ Accept: 'application/json' });
  const token = liveToken();
  if (token) headers.set('Authorization','Bearer '+token);
  if (body !== undefined) headers.set('Content-Type','application/json');
  const response = await fetch(base+path,{ method, headers, body:body===undefined?undefined:JSON.stringify(body),cache:'no-store' });
  const data = await response.json().catch(()=>null);
  if (!response.ok) {
    if (response.status===401 && token && liveToken()===token) {
      setLiveToken(null);
      window.dispatchEvent(new Event('rc-live-session-expired'));
    }
    const detail=typeof data?.detail==='string'?data.detail:Array.isArray(data?.detail)?data.detail.map((x:{msg:string})=>x.msg).join('; '):'Request failed ('+response.status+')';
    throw new LiveError(response.status,detail);
  }
  if(data===null) throw new Error('FastAPI returned no JSON. Check live backend and proxy configuration.');
  return data as T;
}
export type Account = {id:string;email:string;full_name:string;role:'customer'|'owner'|'delivery_partner'|'admin'|'staff';approval_status?:'pending'|'approved'|'rejected';is_active?:boolean};
export type Product = {id:string;name:string;brand:string;category:string;unit_type:string;pack_size_value:string;pack_size_unit:string};
export type CheckoutLine = {inventory_id:string;quantity:string;expected_unit_price_paise:number};
export type BasketLine = {store_id:string;product_id:string;store_name:string;quantity_milli:number;unit_type:string;price_paise:number;unit_price_paise:number;product_name?:string;product_brand?:string;product_category?:string;mrp_paise?:number};
export type Proposal = {session_id?:string;revision?:number;tool_calls?:{tool_name:string;outcome:string;duration_ms:number}[];intent_draft?:{normalized_request:string;language:string};status:string;trace:string[];message?:string;intent?:{clarification:string[]};choices?:Record<string,Product[]>;checkout_items?:CheckoutLine[];basket?:{status:string;items?:BasketLine[];total_paise?:number;delivery_paise?:number;estimated_eta_minutes?:number}};
export type Order = {order_id:string;status:string;delivery_status?:string;payment_status?:string;refunded_total_paise?:number;payable_paise?:number;merchandise_total_paise?:number;store_id?:string;product_id?:string;quantity?:string;unit_type?:string;total_paise?:number;address?:string|null;latitude?:number|null;longitude?:number|null;product_name?:string;route?:{basis:string;batch_id?:string;drop_rank?:number;distance_km?:number;estimated_travel_and_wait_minutes?:number;fallback_reason?:string|null;stops:{id:string;arrival_min:number}[]}};
export type Notification = {id:string;order_id:string;event:string;created_at:string;read_at:string|null};
export const money=(paise:number|undefined|null)=>paise==null?'—':new Intl.NumberFormat('en-IN',{style:'currency',currency:'INR'}).format(paise/100);

export type Transcript={text:string;language:string;language_probability:number|null;language_selection:string;requires_review:boolean;duration_seconds:number};
export async function liveUpload<T>(path:string,blob:Blob):Promise<T>{
  return upload<T>(path,blob,'POST');
}
export async function upload<T>(path:string,blob:Blob,method:'POST'|'PUT'):Promise<T>{
  const headers=new Headers({'Content-Type':blob.type||'application/octet-stream',Accept:'application/json'});
  const token=liveToken();if(token)headers.set('Authorization','Bearer '+token);
  const response=await fetch(base+path,{method,headers,body:blob,cache:'no-store'});
  const data=await response.json().catch(()=>null);
  if(!response.ok){
    if(response.status===401&&token&&liveToken()===token){setLiveToken(null);window.dispatchEvent(new Event('rc-live-session-expired'));}
    throw new LiveError(response.status,typeof data?.detail==='string'?data.detail:'Media request failed ('+response.status+')');
  }
  if(data===null)throw new Error('Invalid media response');
  return data as T;
}

export async function liveBlob(path:string):Promise<Blob>{
  const headers=new Headers();const token=liveToken();if(token)headers.set('Authorization','Bearer '+token);
  const r=await fetch(base+path,{headers,cache:'no-store'});
  if(!r.ok){if(r.status===401&&token&&liveToken()===token){setLiveToken(null);window.dispatchEvent(new Event('rc-live-session-expired'))}throw new LiveError(r.status,'Private image unavailable')}
  return r.blob();
}
