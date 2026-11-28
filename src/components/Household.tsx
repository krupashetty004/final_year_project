import {Tr,usePortalLocale} from './PortalLocale';
import {useEffect,useRef,useState} from 'react';
import {Button} from './ui/Button';
import {live,liveUpload,type Product} from '../lib/liveApi';

type Cart=Record<string,{product:Product;qty:string}>;
type Saved={id:string;name:string;items:{product:Product;quantity_milli:number}[]|null};
type Repeat=Product&{quantity:string;estimated_due:string;interval_days:number;observed_purchase_days:number;synthetic_history:boolean};
type Recipe={id:string;name:string;text:string;note:string};
export function Household({cart,language,disabled,onCart,onText}:{cart:Cart;language:string;disabled:boolean;onCart:(c:Cart)=>void;onText:(s:string,lang:string)=>void}){
  const {t}=usePortalLocale();
 const [name,setName]=useState(''),[lists,setLists]=useState<Saved[]>([]),[repeat,setRepeat]=useState<{enabled:boolean;items:Repeat[];notice?:string}|null>(null),[recipes,setRecipes]=useState<Recipe[]>([]);
 const [file,setFile]=useState<File|null>(null),[ocr,setOCR]=useState(''),[ocrLang,setOCRLang]=useState(language),[busy,setBusy]=useState(false),[error,setError]=useState('');
 async function work(fn:()=>Promise<void>){if(busy)return;setBusy(true);setError('');try{await fn()}catch(e){setError(e instanceof Error?e.message:'Request failed')}finally{setBusy(false)}}
 const consentEpoch=useRef(0);
 async function refresh(){const epoch=consentEpoch.current;const [l,r,c]=await Promise.all([live<Saved[]>('/household/lists'),live<{enabled:boolean;items:Repeat[];notice?:string}>('/household/repeat'),live<Recipe[]>('/household/recipes')]);setLists(l);if(epoch===consentEpoch.current)setRepeat(r);setRecipes(c)}
 useEffect(()=>{void work(refresh);const change=()=>{consentEpoch.current++;setRepeat(null)};window.addEventListener('rc-preferences-changed',change);return()=>window.removeEventListener('rc-preferences-changed',change)},[]);
 return <div className="border rounded-lg p-3 space-y-3">
  <h3 className="font-semibold"><Tr>Household shopping planner</Tr></h3>
  <Button size="sm" variant="secondary" disabled={busy} onClick={()=>void work(refresh)}><Tr>Refresh lists and reminders</Tr></Button>
  {error&&<p role="alert" className="text-sm text-red-700">{error}</p>}
  <h4 className="text-sm font-medium"><Tr>Repeat-purchase suggestions</Tr></h4>
  {!repeat?.enabled?<p className="text-xs"><Tr>Enable purchase-history personalization in Discover nearby products first.</Tr></p>:<><p className="text-xs">{repeat.notice}</p>{!repeat.items.length&&<p className="text-xs"><Tr>Not enough regular purchase history or nothing due soon.</Tr></p>}{repeat.items.map(p=><div key={p.id} className="text-sm border-t pt-2"><p>{p.name} · estimated due {p.estimated_due} · every {p.interval_days} days</p><p className="text-xs">{p.observed_purchase_days} observed purchase days{p.synthetic_history?' · includes synthetic history':''}</p><Button size="sm" variant="secondary" disabled={disabled} onClick={()=>onCart({...cart,[p.id]:{product:p,qty:p.quantity}})}><Tr>Review in cart</Tr></Button></div>)}</>}
  <h4 className="text-sm font-medium"><Tr>Saved exact-product lists</Tr></h4>
  <input className="border rounded p-2 w-full text-sm" placeholder={t("List name")} maxLength={80} value={name} onChange={e=>setName(e.target.value)}/>
  <Button size="sm" disabled={busy||disabled||!name.trim()||!Object.keys(cart).length} onClick={()=>void work(async()=>{await live('/household/lists','POST',{name,items:Object.values(cart).map(x=>({product_id:x.product.id,quantity_milli:Math.round(Number(x.qty)*1000),unit_type:x.product.unit_type}))});setName('');await refresh()})}><Tr>Save current cart as list</Tr></Button>
  {lists.map(l=><div key={l.id} className="border-t pt-2 text-sm flex flex-wrap gap-2 items-center"><span className="flex-1">{l.name} · {l.items?.length||0} products</span><Button size="sm" variant="secondary" disabled={disabled||!l.items?.length} onClick={()=>{if(window.confirm(t("Replace current cart with this saved list? Prices and availability will be checked again.")))onCart(Object.fromEntries((l.items||[]).map(x=>[x.product.id,{product:x.product,qty:String(x.quantity_milli/1000)}])))}}><Tr>Load</Tr></Button><Button size="sm" variant="ghost" disabled={busy} onClick={()=>{if(window.confirm(t("Delete this saved list?")))void work(async()=>{await live('/household/lists/'+l.id,'DELETE');await refresh()})}}><Tr>Delete</Tr></Button></div>)}
  <h4 className="text-sm font-medium"><Tr>Recipe-inspired grocery drafts</Tr></h4>
  {recipes.map(r=><div key={r.id} className="text-sm border-t pt-2"><p>{r.name}</p><p className="text-xs">{r.note}</p><Button size="sm" variant="secondary" disabled={disabled} onClick={()=>{if(window.confirm(t("Replace current shopping text with an editable ingredient draft?")))onText(r.text,'en')}}><Tr>Review ingredients</Tr></Button></div>)}
  <h4 className="text-sm font-medium"><Tr>Shopping-list image OCR</Tr></h4>
  <p className="text-xs">Local Tesseract; printed text baseline, handwriting accuracy unverified. Images are not retained by this endpoint.</p>
  <select aria-label={t("OCR language")} className="border rounded p-2 text-sm" value={ocrLang} onChange={e=>setOCRLang(e.target.value)} disabled={busy||disabled}>{['en','kn','hi','te'].map(l=><option key={l}>{l}</option>)}</select>
  <input type="file" accept="image/jpeg,image/png,image/webp" disabled={busy||disabled} className="block w-full text-xs" onChange={e=>{const f=e.target.files?.[0];setOCR('');if(f&&f.size<=8*1024*1024&&['image/jpeg','image/png','image/webp'].includes(f.type))setFile(f);else{setFile(null);setError('Choose a supported image up to 8 MiB')}e.target.value=''}}/>
  <Button size="sm" disabled={busy||disabled||!file} onClick={()=>void work(async()=>{if(!file)return;const r=await liveUpload<{text:string}>('/household/list-ocr?language='+ocrLang,file);setOCR(r.text);setFile(null)})}><Tr>Extract text</Tr></Button>
  {ocr&&<><textarea aria-label={t("Review extracted text")} className="border rounded p-2 w-full text-sm" value={ocr} onChange={e=>setOCR(e.target.value)} rows={4}/><Button size="sm" disabled={disabled} onClick={()=>{if(window.confirm(t("Verify every quantity and item; put each line in quantity unit product order. Use as editable request?")))onText(ocr,ocrLang)}}><Tr>Use reviewed text</Tr></Button></>}
 </div>
}
