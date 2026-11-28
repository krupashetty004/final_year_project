import {useEffect,useState,type ReactNode} from 'react';
import {Button} from './ui/Button';
import {Card,CardHeader,CardContent} from './ui/Card';
import {live,money} from '../lib/liveApi';
import {Tr,sectionId} from './PortalLocale';
const field='w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm';
function Panel({title,children}:{title:string;children:ReactNode}){return <section id={sectionId(title)} tabIndex={-1} className="scroll-mt-28 min-w-0"><Card><CardHeader><h2 className="font-semibold"><Tr>{title}</Tr></h2></CardHeader><CardContent className="space-y-3">{children}</CardContent></Card></section>}
function useRequest(){
 const [busy,setBusy]=useState(false),[error,setError]=useState(''),[notice,setNotice]=useState('');
 async function work(fn:()=>Promise<void>){if(busy)return;setBusy(true);setError('');setNotice('');try{await fn()}catch(e){setError(e instanceof Error?e.message:'Request failed')}finally{setBusy(false)}}
 return {busy,error,notice,setNotice,work}
}
function Messages({error,notice}:{error:string;notice:string}){return <>{error&&<p role="alert" className="text-sm text-red-700">{error}</p>}{notice&&<p role="status" className="text-sm text-teal-700">{notice}</p>}</>}
type Address={id:string;label:string;address:string;latitude:number;longitude:number};
export function AddressBook({lat,lon,address,disabled,onSelect}:{lat:string;lon:string;address:string;disabled:boolean;onSelect:(a:Address)=>void}){
 const w=useRequest(),[items,setItems]=useState<Address[]>([]),[label,setLabel]=useState('Home'),[draft,setDraft]=useState('');
 const load=async()=>setItems(await live('/portal/customer/addresses'));
 useEffect(()=>{void w.work(load)},[]);
 return <div className="rounded border p-3 space-y-2"><h3 className="font-medium"><Tr>Saved addresses</Tr></h3><Messages {...w}/>
 <p className="text-xs text-slate-600">Select a saved address to set delivery coordinates before generating a basket. Saved addresses are private to your account.</p>
 {items.map(a=><div key={a.id} className="flex flex-wrap gap-2 border-t pt-2 text-sm"><div className="flex-1 min-w-0 break-words">{a.label} · {a.address}</div><Button size="sm" variant="secondary" disabled={disabled||w.busy} onClick={()=>onSelect(a)}><Tr>Use</Tr></Button><Button size="sm" variant="ghost" disabled={w.busy} onClick={()=>{if(confirm('Remove this saved address? Existing orders are unchanged.'))void w.work(async()=>{await live('/portal/customer/addresses/'+a.id,'DELETE');await load()})}}><Tr>Remove</Tr></Button></div>)}
 <input className={field} aria-label="Address label" value={label} maxLength={40} onChange={e=>setLabel(e.target.value)}/><textarea className={field} aria-label="Address to save" placeholder="Address to save" value={draft||address} maxLength={500} onChange={e=>setDraft(e.target.value)}/>
 <Button size="sm" variant="secondary" disabled={disabled||w.busy||!lat.trim()||!lon.trim()||!(draft||address).trim()} onClick={()=>void w.work(async()=>{await live('/portal/customer/addresses','POST',{label,address:draft||address,latitude:Number(lat),longitude:Number(lon)});await load();setDraft('');w.setNotice('Address saved')})}><Tr>Save current coordinates and address</Tr></Button>
 </div>
}
type Day={day:string;revenue_paise:number|string;gross_profit_paise:number|string;synthetic_rows:number;sale_rows:number};
export function StoreAnalytics({storeId}:{storeId:string}){
 const w=useRequest(),[data,setData]=useState<{days:Day[];basis:string}|null>(null);
 const load=async()=>setData(await live('/portal/merchant/stores/'+storeId+'/analytics'));
 useEffect(()=>{void w.work(load)},[storeId]);
 const days=data?.days||[],max=Math.max(1,...days.map(d=>Number(d.revenue_paise))),sum=days.reduce((n,d)=>n+Number(d.revenue_paise),0),gross=days.reduce((n,d)=>n+Number(d.gross_profit_paise),0);
 return <Panel title="Store analytics"><Messages {...w}/><Button size="sm" variant="secondary" disabled={w.busy} onClick={()=>void w.work(load)}><Tr>Refresh sales</Tr></Button>
 {data&&<><div className="grid sm:grid-cols-2 gap-2"><div className="rounded bg-slate-50 p-3"><p className="text-xs"><Tr>30-day recorded revenue</Tr></p><p className="text-xl font-semibold">{money(sum)}</p></div><div className="rounded bg-slate-50 p-3"><p className="text-xs"><Tr>Estimated gross profit</Tr></p><p className="text-xl font-semibold">{money(gross)}</p></div></div>
 <svg role="img" aria-label="Daily recorded sales revenue over 30 days" viewBox="0 0 600 160" className="w-full h-auto"><line x1="12" y1="140" x2="590" y2="140" stroke="#cbd5e1"/>{days.map((d,i)=>{const h=120*Number(d.revenue_paise)/max;return <rect key={d.day} x={12+i*19} y={140-h} width={14} height={h} fill={d.synthetic_rows?'#64748b':'#0f766e'}><title>{d.day}: {money(Number(d.revenue_paise))}</title></rect>})}<text x="12" y="155" fontSize="11" fill="#475569">{days[0]?.day}</text><text x="590" y="155" textAnchor="end" fontSize="11" fill="#475569">{days.at(-1)?.day}</text></svg>
 <p className="text-xs">Grey bars include synthetic sales; teal bars have no synthetic sales. {days.reduce((n,d)=>n+Number(d.synthetic_rows),0)} synthetic sale rows.</p><details><summary className="text-sm"><Tr>Daily data table</Tr></summary><div className="overflow-x-auto"><table className="w-full text-xs"><thead><tr><th scope="col"><Tr>Date</Tr></th><th scope="col"><Tr>Revenue</Tr></th><th scope="col"><Tr>Gross profit</Tr></th></tr></thead><tbody>{days.map(d=><tr key={d.day}><td>{d.day}</td><td>{money(Number(d.revenue_paise))}</td><td>{money(Number(d.gross_profit_paise))}</td></tr>)}</tbody></table></div></details><p className="text-xs text-slate-600">{data.basis}</p></>}
 </Panel>
}
type Candidate={id:string;name:string;brand:string;unit_type:string;mrp_paise:number;default_cost_paise:number};
export function MerchantOnboard({storeId,onChanged}:{storeId:string;onChanged:()=>Promise<void>}){
 const w=useRequest(),[q,setQ]=useState(''),[products,setProducts]=useState<Candidate[]>([]),[id,setId]=useState(''),[cost,setCost]=useState(''),[price,setPrice]=useState('');
 const selected=products.find(p=>p.id===id);
 return <details className="rounded border p-3 space-y-2"><summary className="font-medium"><Tr>Catalogue onboarding</Tr></summary><Messages {...w}/>
 <p className="text-xs">Create zero-stock listings for existing master products. Add physical batches separately. Initial price must satisfy MRP and store minimum markup.</p><div className="flex gap-2"><input className={field} aria-label="Search unlisted master products" value={q} onChange={e=>setQ(e.target.value)}/><Button size="sm" variant="secondary" disabled={w.busy} onClick={()=>void w.work(async()=>{setProducts(await live('/portal/merchant/stores/'+storeId+'/unlisted-products?q='+encodeURIComponent(q)));setId('')})}><Tr>Search</Tr></Button></div>
 <select className={field} aria-label="Exact master SKU" value={id} onChange={e=>{const p=products.find(x=>x.id===e.target.value);setId(e.target.value);setCost(p?String(p.default_cost_paise/100):'');setPrice(p?String(p.mrp_paise/100):'')}}><option value=""><Tr>Select exact product</Tr></option>{products.map(p=><option key={p.id} value={p.id}>{p.name} · {p.brand} · {p.unit_type}</option>)}</select>
 {selected&&<><p className="text-xs">Catalogue MRP {money(selected.mrp_paise)}</p><label className="text-sm">Cost (₹)<input className={field} type="number" min="0" step=".01" value={cost} onChange={e=>setCost(e.target.value)}/></label><label className="text-sm">Initial selling price (₹)<input className={field} type="number" min=".01" step=".01" value={price} onChange={e=>setPrice(e.target.value)}/></label><Button size="sm" disabled={w.busy||!cost.trim()||!price.trim()} onClick={()=>{if(confirm('Create a zero-stock listing at this price?'))void w.work(async()=>{await live('/portal/merchant/stores/'+storeId+'/inventory','POST',{product_id:id,cost_price_paise:Math.round(Number(cost)*100),selling_price_paise:Math.round(Number(price)*100)});setId('');await onChanged();w.setNotice('Listing created; receive batches before selling')})}}><Tr>Create listing</Tr></Button></>}
 </details>
}
export function CreateStore({onCreated}:{onCreated:()=>Promise<void>}){
 const w=useRequest(),[fields,setFields]=useState<Record<string,string>>({name:'',address:'',city:'',state:'Karnataka',pincode:'',latitude:'',longitude:''});
 return <details className="rounded border p-3"><summary className="font-medium"><Tr>Create store</Tr></summary><form className="space-y-2 mt-2" onSubmit={e=>{e.preventDefault();void w.work(async()=>{await live('/portal/merchant/stores','POST',{...fields,latitude:Number(fields.latitude),longitude:Number(fields.longitude)});setFields({...fields,name:'',address:''});await onCreated();w.setNotice('Store submitted for administrator verification')})}}><Messages {...w}/>{Object.entries(fields).map(([k,v])=><label key={k} className="block text-sm">{k}<input required className={field} value={v} type={['latitude','longitude'].includes(k)?'number':'text'} step="any" onChange={e=>setFields(f=>({...f,[k]:e.target.value}))}/></label>)}<Button type="submit" disabled={w.busy}><Tr>Submit unverified store</Tr></Button></form></details>
}
export function ProvisionAccount({onCreated}:{onCreated:()=>Promise<void>}){
 const w=useRequest(),[email,setEmail]=useState(''),[name,setName]=useState(''),[password,setPassword]=useState(''),[role,setRole]=useState('owner');
 return <Panel title="Provision account"><Messages {...w}/><form className="space-y-2" onSubmit={e=>{e.preventDefault();void w.work(async()=>{await live('/portal/admin/provision','POST',{email,full_name:name,password,role});setPassword('');setEmail('');setName('');await onCreated();w.setNotice('Account created. Share credentials securely outside the application.')})}}><p className="text-xs">Administrator-only merchant or rider provisioning. No admin accounts are created here.</p><input aria-label="New account email" type="email" className={field} required value={email} onChange={e=>setEmail(e.target.value)}/><input aria-label="New account name" className={field} required value={name} onChange={e=>setName(e.target.value)}/><input aria-label="Private initial password" type="password" autoComplete="new-password" minLength={12} maxLength={72} className={field} required value={password} onChange={e=>setPassword(e.target.value)}/><select aria-label="Role" className={field} value={role} onChange={e=>setRole(e.target.value)}><option value="owner"><Tr>Merchant</Tr></option><option value="delivery_partner"><Tr>Delivery partner</Tr></option></select><Button type="submit" disabled={w.busy}><Tr>Provision</Tr></Button></form></Panel>
}
export function RiderHistory(){
 const w=useRequest(),[items,setItems]=useState<{id:string;order_id:string;status:string;assigned_at:string;ended_at:string|null}[]>([]);
 return <Panel title="Rider history"><Messages {...w}/><Button variant="secondary" disabled={w.busy} onClick={()=>void w.work(async()=>setItems(await live('/portal/rider/history')))}><Tr>Load history</Tr></Button>{items.map(i=><p key={i.id} className="text-sm border-b py-2">{i.order_id.slice(0,8)} · {i.status} · {new Date(i.assigned_at).toLocaleString()}</p>)}<p className="text-xs">Last 50 assignment records; no previous customer address displayed.</p></Panel>
}
type Point={id:string;label:string;latitude:number;longitude:number};
export function RouteOverview({points}:{points:Point[]}){
 const valid=points.filter(p=>Number.isFinite(p.latitude)&&Number.isFinite(p.longitude));
 if(valid.length<2)return null;
 const xs=valid.map(p=>p.longitude),ys=valid.map(p=>p.latitude),minX=Math.min(...xs),maxX=Math.max(...xs),minY=Math.min(...ys),maxY=Math.max(...ys);
 const scale=Math.min(272/Math.max(maxX-minX,.00001),132/Math.max(maxY-minY,.00001));
 const coords=valid.map(p=>({x:160+(p.longitude-(minX+maxX)/2)*scale,y:90-(p.latitude-(minY+maxY)/2)*scale,p}));
 return <div className="border rounded p-2"><svg viewBox="0 0 320 180" role="img" aria-label="Schematic pickup stop locations, not road geometry" className="w-full bg-slate-50 rounded"><polyline points={coords.map(c=>c.x+','+c.y).join(' ')} fill="none" stroke="#0f766e" strokeWidth="2" strokeDasharray="5 4"/>{coords.map((c,i)=><g key={c.p.id}><circle cx={c.x} cy={c.y} r="10" fill="#0f766e"/><text x={c.x} y={c.y+4} textAnchor="middle" fontSize="10" fill="white">{i+1}</text></g>)}</svg><p className="text-xs">Stop sequence schematic only; not roads or live GPS. No third-party map requests.</p>{valid.map((p,i)=><div className="text-xs flex justify-between gap-2" key={p.id}><span>{i+1}. {p.label}</span><button className="underline" type="button" onClick={()=>{if(confirm('Open this stop in OpenStreetMap? Its coordinates will be shared with OpenStreetMap.'))window.open('https://www.openstreetmap.org/?mlat='+p.latitude+'&mlon='+p.longitude+'#map=17/'+p.latitude+'/'+p.longitude,'_blank','noopener,noreferrer')}}><Tr>Open map</Tr></button></div>)}</div>
}
