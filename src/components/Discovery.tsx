import {Tr,usePortalLocale} from './PortalLocale';
import {useEffect,useState} from 'react';
import {Button} from './ui/Button';
import {live,money,type Product} from '../lib/liveApi';

type Pref={personalized:boolean;favorite_categories:string[];favorite_brands:string[]};
type Result=Product&{reason:string;store_name:string;unit_price_paise:number;delivery_estimate_paise:number;single_unit_total_paise:number;distance_km:number};
export function Discovery({lat,lon,budget,disabled,onAdd}:{lat:string;lon:string;budget:string;disabled:boolean;onAdd:(p:Product)=>void}){
  const {t}=usePortalLocale();
  const [pref,setPref]=useState<Pref>({personalized:false,favorite_categories:[],favorite_brands:[]}),[categories,setCategories]=useState(''),[brands,setBrands]=useState('');
  const [q,setQ]=useState(''),[result,setResult]=useState<{items:Result[];mode:string;personalized:boolean;notice:string}|null>(null),[busy,setBusy]=useState(false),[error,setError]=useState('');
  useEffect(()=>{live<Pref>('/shopping/preferences').then(p=>{setPref(p);setCategories(p.favorite_categories.join(', '));setBrands(p.favorite_brands.join(', '))}).catch(e=>setError(e.message))},[]);
  useEffect(()=>{setResult(null)},[lat,lon,budget]);
  async function work(fn:()=>Promise<void>){if(busy)return;setBusy(true);setError('');try{await fn()}catch(e){setError(e instanceof Error?e.message:'Request failed')}finally{setBusy(false)}}
  async function save(enabled:boolean){const p=await live<Pref>('/shopping/preferences','PUT',{personalized:enabled,favorite_categories:categories.split(',').map(x=>x.trim()).filter(Boolean),favorite_brands:brands.split(',').map(x=>x.trim()).filter(Boolean)});setPref(p);setCategories(p.favorite_categories.join(', '));setBrands(p.favorite_brands.join(', '));setResult(null);window.dispatchEvent(new Event('rc-preferences-changed'))}
  async function search(){if(!lat.trim()||!lon.trim())throw Error('Set your location first');const params=new URLSearchParams({lat,lon,q});if(budget.trim()){const b=Math.round(Number(budget)*100);if(!Number.isSafeInteger(b)||b<=0)throw Error('Enter a valid budget');params.set('budget_paise',String(b))}setResult(await live('/shopping/discover?'+params))}
  const field='w-full border rounded-lg p-2 text-sm';
  return <div className="border rounded-lg p-3 space-y-3">
    <h3 className="font-semibold"><Tr>Discover nearby products</Tr></h3><p className="text-xs text-slate-600"><Tr>Regional aliases and optional local semantic search. Prices are the store's current approved prices, never personalized.</Tr></p>
    {error&&<p role="alert" className="text-sm text-red-700">{error}</p>}
    <label className="flex gap-2 text-sm"><input type="checkbox" checked={pref.personalized} disabled={busy||disabled} onChange={e=>void work(()=>save(e.target.checked))}/><Tr>Allow my purchase history and saved preferences to personalize suggestions</Tr></label>
    {pref.personalized&&<><input className={field} aria-label={t("Favorite categories")} placeholder={t("Favorite categories, comma separated")} value={categories} onChange={e=>setCategories(e.target.value)}/><input className={field} aria-label={t("Favorite brands")} placeholder={t("Favorite brands, comma separated")} value={brands} onChange={e=>setBrands(e.target.value)}/><Button size="sm" variant="secondary" disabled={busy||disabled} onClick={()=>void work(()=>save(true))}><Tr>Save preferences</Tr></Button></>}
    <input className={field} aria-label={t("Semantic search query")} value={q} placeholder={t("Search products or leave blank for suggestions")} onChange={e=>{setQ(e.target.value);setResult(null)}}/>
    <Button size="sm" disabled={busy||disabled} onClick={()=>void work(search)}>{t(busy?'Loading…':'Find nearby products')}</Button>
    {result&&<><p className="text-xs">{result.mode.replaceAll('_',' ')} · {t(result.personalized?'Opt-in personalized':'Not personalized')}</p>{!result.items.length&&<p className="text-sm"><Tr>No matching sellable offers in this location and budget.</Tr></p>}
    {result.items.map(p=><div className="border-t pt-2 text-sm" key={p.id}><p className="font-medium">{p.name} · {p.brand}</p><p>{p.reason} · {p.store_name} · {p.distance_km} km</p><p>{money(p.unit_price_paise)} per {p.unit_type} + {money(p.delivery_estimate_paise)} estimated delivery</p><Button variant="secondary" size="sm" disabled={disabled||busy} onClick={()=>onAdd(p)}><Tr>Add exact SKU to cart</Tr></Button></div>)}
    <p className="text-xs text-slate-600">{result.notice}</p></>}
  </div>
}
