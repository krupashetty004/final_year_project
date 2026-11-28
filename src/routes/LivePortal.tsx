import React,{useEffect,useRef,useState} from 'react';
import {Link} from 'react-router-dom';
import {ArrowRight,BadgeCheck,ShieldCheck,ShoppingBasket,Store,Truck,UserRound} from 'lucide-react';
import {PasswordPanel} from '../components/PasswordPanel';
import {PortalLocale,PortalNav,LanguagePicker,Tr,sectionId,usePortalLocale} from '../components/PortalLocale';
import {AddressBook,StoreAnalytics,MerchantOnboard,CreateStore,ProvisionAccount,RiderHistory,RouteOverview} from '../components/PortalExtras';
import {OfflineQueue} from '../components/OfflineQueue';
import {enqueue,sync,type StockBody} from '../lib/offlineStock';
import {Household} from '../components/Household';
import {ProactivePanel} from '../components/ProactivePanel';
import {Discovery} from '../components/Discovery';
import {ShelfVision} from '../components/ShelfVision';
import {VoiceInput,speakLocal} from '../components/VoiceInput';
import {Button} from '../components/ui/Button';
import {Card,CardHeader,CardContent} from '../components/ui/Card';
import {live,liveToken,setLiveToken,money,type Account,type Product,type Proposal,type Order,type Notification} from '../lib/liveApi';
import {CatalogueCache} from '../lib/catalogueCache';
import {useOnlineStatus} from '../hooks/useOnlineStatus';
import {OfflineIndicator} from '../components/OfflineIndicator';
import {PWAInstallButton} from '../components/PWAInstallButton';

const field='w-full border border-slate-300 rounded-lg px-3 py-2 text-sm bg-white focus:outline-teal-600';
const small='text-xs text-slate-500';
const commerce='/commerce';
const errorText=(e:unknown)=>e instanceof Error?e.message:'Request failed';
function Section({title,children}:{title:string;children:React.ReactNode}){
  return <section id={sectionId(title)} tabIndex={-1} className="min-w-0 scroll-mt-28"><Card><CardHeader><h2 className="font-semibold text-lg"><Tr>{title}</Tr></h2></CardHeader><CardContent className="space-y-4">{children}</CardContent></Card></section>;
}
function Field({label,children}:{label:string;children:React.ReactNode}){
  return <label className="block space-y-1"><span className="text-sm font-medium text-slate-700"><Tr>{label}</Tr></span>{children}</label>;
}
function useWork(){
  const [error,setError]=useState(''),[notice,setNotice]=useState(''),[busy,setBusy]=useState(false);
  const running=useRef(false);
  async function work(fn:()=>Promise<void>){
    if(running.current)return;
    running.current=true;setBusy(true);setError('');setNotice('');
    try{await fn()}catch(e){setError(errorText(e))}finally{running.current=false;setBusy(false)}
  }
  return {error,notice,busy,work,setNotice};
}
function Feedback({error,notice,busy}:{error:string;notice:string;busy:boolean}){
  const {t}=usePortalLocale();
  return <>{error&&<p role="alert" className="rounded-lg bg-red-50 p-3 text-red-800 text-sm">{t(error)}</p>}{notice&&<p role="status" className="rounded-lg bg-teal-50 p-3 text-teal-800 text-sm">{t(notice)}</p>}{busy&&<p role="status" className={small}><Tr>Working…</Tr></p>}</>;
}
type AccessRole='customer'|'owner'|'delivery_partner'|'admin';
const accessRoles=[
  {id:'customer' as const,label:'Customer',description:'Shop everyday essentials from nearby stores.',icon:ShoppingBasket},
  {id:'owner' as const,label:'Merchant',description:'Manage your local store and inventory.',icon:Store},
  {id:'delivery_partner' as const,label:'Delivery agent',description:'Accept and manage local deliveries.',icon:Truck},
  {id:'admin' as const,label:'Administrator',description:'Review access and coordinate operations.',icon:ShieldCheck},
];
function Auth({onLogin}:{onLogin:(user:Account)=>void}){
  const {t}=usePortalLocale();
  const [register,setRegister]=useState(false),[role,setRole]=useState<AccessRole>('customer');
  const [email,setEmail]=useState(''),[password,setPassword]=useState(''),[name,setName]=useState('');
  const w=useWork();
  const selected=accessRoles.find(item=>item.id===role)!;
  const submit=()=>void w.work(async()=>{
    if(register){
      if(role==='customer'){
        await live('/auth/register','POST',{email,password,full_name:name});
      }else{
        const request=await live<{request_id:string;role:AccessRole;status:string}>('/auth/apply','POST',{email,password,full_name:name,role});
        if(request.status!=='pending'||request.role!==role)throw new Error('The server did not confirm an administrator review request.');
        setRegister(false);setPassword('');setName('');
        w.setNotice('Your request is pending review by an administrator. Sign in with this role after approval.');
        return;
      }
    }
    const result=await live<{access_token:string}>('/auth/login','POST',{email,password});
    setLiveToken(result.access_token);
    try{
      const account=await live<Account>('/auth/me');
      if(account.role!==role)throw new Error('This account belongs to a different role. Choose the matching account type.');
      onLogin(account);
    }catch(e){
      try{await live('/auth/logout','POST')}catch{}
      setLiveToken(null);
      throw e;
    }
  });
  return <div className="mx-auto grid min-h-[calc(100vh-7rem)] max-w-6xl items-center gap-6 py-6 lg:grid-cols-[1.05fr_.95fr] lg:gap-10">
    <aside className="relative hidden min-h-[620px] overflow-hidden rounded-[2rem] bg-gradient-to-br from-emerald-950 via-emerald-900 to-teal-700 p-10 text-white shadow-2xl lg:flex lg:flex-col lg:justify-between">
      <div aria-hidden="true" className="absolute -right-24 -top-20 h-80 w-80 rounded-full bg-teal-300/10 blur-3xl"/>
      <div aria-hidden="true" className="absolute -bottom-28 -left-20 h-72 w-72 rounded-full bg-amber-300/10 blur-3xl"/>
      <div className="relative">
        <div className="inline-flex items-center gap-2 rounded-full border border-white/15 bg-white/10 px-4 py-2 text-sm text-emerald-50">
          <ShoppingBasket size={17}/><span><Tr>Neighborhood commerce, made simpler</Tr></span>
        </div>
        <h1 className="mt-10 max-w-lg text-4xl font-semibold leading-tight tracking-tight xl:text-5xl"><Tr>Everyday essentials, closer to home.</Tr></h1>
        <p className="mt-5 max-w-lg text-base leading-7 text-emerald-50/85"><Tr>Shop local stores, build a grounded basket, and follow each order from preparation to delivery.</Tr></p>
        <div className="mt-8 grid max-w-lg grid-cols-2 gap-3">
          {[
            ['Fresh picks','Fresh produce and daily essentials'],
            ['Local shops','Independent neighbourhood merchants'],
            ['Clear checkout','See the confirmed total before placing an order'],
            ['Human oversight','Role access reviewed by an administrator'],
          ].map(([eyebrow,title])=><div key={eyebrow} className="rounded-2xl border border-white/10 bg-white/[0.07] p-4 backdrop-blur-sm">
            <p className="text-xs font-medium uppercase tracking-wide text-emerald-100/70"><Tr>{eyebrow}</Tr></p>
            <p className="mt-2 text-sm font-medium leading-5 text-white"><Tr>{title}</Tr></p>
          </div>)}
        </div>
      </div>
      <div className="relative flex items-center gap-3 border-t border-white/15 pt-5 text-sm text-emerald-50/80">
        <BadgeCheck size={18}/><span><Tr>Thoughtful local shopping, with people in control.</Tr></span>
      </div>
    </aside>
    <section className="mx-auto w-full max-w-xl rounded-[1.75rem] border border-slate-200 bg-white p-5 shadow-xl shadow-slate-900/5 sm:p-8">
      <div className="mb-6 flex items-start gap-3">
        <div className="flex h-12 w-12 shrink-0 items-center justify-center rounded-2xl bg-emerald-50 text-emerald-800"><ShoppingBasket size={23}/></div>
        <div><p className="text-sm font-semibold text-emerald-800">RETAIL CONNECT</p><h2 className="mt-1 text-2xl font-semibold tracking-tight text-slate-950"><Tr>{register?'Create your account':'Welcome back'}</Tr></h2>
          <p className="mt-1 text-sm text-slate-500"><Tr>{register?'Choose how you want to use Retail Connect.':'Sign in to continue to your workspace.'}</Tr></p></div>
      </div>
      <div className="mb-5 grid grid-cols-2 rounded-xl bg-slate-100 p-1" role="tablist" aria-label={t('Account actions')}>
        <button type="button" role="tab" aria-selected={!register} onClick={()=>{setRegister(false);w.setNotice('')}} className={`rounded-lg px-3 py-2.5 text-sm font-medium transition ${!register?'bg-white text-slate-950 shadow-sm':'text-slate-600 hover:text-slate-900'}`}><Tr>Sign in</Tr></button>
        <button type="button" role="tab" aria-selected={register} onClick={()=>{setRegister(true);w.setNotice('')}} className={`rounded-lg px-3 py-2.5 text-sm font-medium transition ${register?'bg-white text-slate-950 shadow-sm':'text-slate-600 hover:text-slate-900'}`}><Tr>Create account</Tr></button>
      </div>
      <fieldset className="mb-5">
        <legend className="mb-2 text-sm font-semibold text-slate-800"><Tr>Choose your account type</Tr></legend>
        <div className="grid grid-cols-2 gap-2">
          {accessRoles.map(item=>{
            const Icon=item.icon,active=role===item.id;
            return <button key={item.id} type="button" aria-label={t(item.label)} aria-pressed={active} onClick={()=>setRole(item.id)}
              className={`min-h-[104px] rounded-xl border p-3 text-left transition focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-emerald-600 ${active?'border-emerald-700 bg-emerald-50 ring-1 ring-emerald-700':'border-slate-200 bg-white hover:border-slate-400 hover:bg-slate-50'}`}>
              <span className={`flex h-8 w-8 items-center justify-center rounded-lg ${active?'bg-emerald-700 text-white':'bg-slate-100 text-slate-600'}`}><Icon size={17}/></span>
              <span className="mt-2 block text-sm font-semibold text-slate-900"><Tr>{item.label}</Tr></span>
              <span className="mt-1 block text-xs leading-4 text-slate-500"><Tr>{item.description}</Tr></span>
            </button>
          })}
        </div>
      </fieldset>
      {register&&role!=='customer'&&<div className="mb-4 flex gap-2 rounded-xl border border-amber-200 bg-amber-50 p-3 text-sm text-amber-950">
        <ShieldCheck className="mt-0.5 shrink-0" size={17}/><p><Tr>New merchant, delivery agent, and administrator accounts stay inactive until an existing administrator approves them.</Tr></p>
      </div>}
      <Feedback {...w}/>
      <form className="mt-4 space-y-3" onSubmit={e=>{e.preventDefault();submit()}}>
        {register&&<Field label="Full name"><input className={field} autoComplete="name" required maxLength={160} value={name} onChange={e=>setName(e.target.value)}/></Field>}
        <Field label="Email"><input className={field} type="email" autoComplete="username" required maxLength={255} value={email} onChange={e=>setEmail(e.target.value)}/></Field>
        <Field label="Password"><input className={field} type="password" autoComplete={register?'new-password':'current-password'} required minLength={register?12:1} maxLength={72} value={password} onChange={e=>setPassword(e.target.value)}/></Field>
        <Button type="submit" disabled={w.busy} className="w-full rounded-xl bg-emerald-800 py-3 hover:bg-emerald-900">
          <Tr>{register?(role==='customer'?'Create customer account':'Submit for admin approval'):'Sign in'}</Tr><ArrowRight size={17}/>
        </Button>
      </form>
      {register&&<p className="mt-4 text-center text-xs leading-5 text-slate-500"><Tr>By continuing, you agree to use accurate account details. Administrator accounts cannot be self-approved.</Tr></p>}
      <div className="mt-6 flex items-center justify-center gap-2 border-t border-slate-100 pt-4 text-xs text-slate-500"><UserRound size={15}/><span><Tr>Selected workspace</Tr>: <Tr>{selected.label}</Tr></span></div>
    </section>
  </div>
}
function LocationFields({lat,lon,setLat,setLon,disabled=false}:{lat:string;lon:string;setLat:(s:string)=>void;setLon:(s:string)=>void;disabled?:boolean}){
  const {t}=usePortalLocale();
  return <div className="grid sm:grid-cols-2 gap-3">
    <Field label="Latitude"><input type="number" step="any" min="-90" max="90" required className={field} value={lat} disabled={disabled} onChange={e=>setLat(e.target.value)}/></Field>
    <Field label="Longitude"><input type="number" step="any" min="-180" max="180" required className={field} value={lon} disabled={disabled} onChange={e=>setLon(e.target.value)}/></Field>
    <Button variant="secondary" disabled={disabled} onClick={()=>navigator.geolocation?.getCurrentPosition(p=>{setLat(String(p.coords.latitude));setLon(String(p.coords.longitude))},()=>window.alert(t("Location permission unavailable. Enter coordinates manually.")))}><Tr>Use my location</Tr></Button>
  </div>
}
function coordinates(lat:string,lon:string){
  if(!lat.trim()||!lon.trim()||!Number.isFinite(Number(lat))||!Number.isFinite(Number(lon))||Math.abs(Number(lat))>90||Math.abs(Number(lon))>180)throw new Error('Enter valid coordinates.');
  return {latitude:Number(lat),longitude:Number(lon)};
}
function Orders({role,onResume}:{role:Account['role'];onResume?:(id:string)=>void}){
  const {t}=usePortalLocale();
  const [orders,setOrders]=useState<Order[]>([]),[filter,setFilter]=useState('all'),[detail,setDetail]=useState<Record<string,{items:{product_id:string;product_name?:string;store_name?:string;quantity:string;unit_type:string;total_paise:number}[];expires_at:string}>>({});
  const w=useWork();
  const reload=()=>live<Order[]>(commerce+'/orders').then(setOrders);
  useEffect(()=>{void w.work(reload)},[]);
  const action=(path:string,body?:unknown)=>void w.work(async()=>{await live(commerce+path,'POST',body);await reload();w.setNotice('Order updated.')});
  return <Section title={role==='owner'?'Store fulfillment':'Order history'}>
    <Feedback {...w}/><Button variant="secondary" disabled={w.busy} onClick={()=>void w.work(reload)}><Tr>Refresh orders</Tr></Button>
    {!orders.length&&!w.busy&&<p className={small}><Tr>No orders returned.</Tr></p>}
    <label className="text-sm">Filter status<select className={field} value={filter} onChange={e=>setFilter(e.target.value)}><option value="all"><Tr>All</Tr></option>{Array.from(new Set(orders.map(o=>o.status))).map(s=><option key={s}>{s}</option>)}</select></label>{orders.filter(o=>filter==='all'||o.status===filter).map((o,i)=><div className="border rounded-lg p-3 space-y-2" key={o.order_id+'-'+i}>
      <p className="font-medium">{o.status.replaceAll('_',' ')} <span className={small}>{o.order_id.slice(0,8)}</span></p>
      {role==='owner'?<p className="text-sm">{o.product_name||o.product_id?.slice(0,8)} · {o.quantity} {o.unit_type} · {money(o.total_paise)}</p>:<p className="text-sm">{money(o.payable_paise??o.merchandise_total_paise)} · {o.delivery_status||'Delivery not confirmed'} · {o.payment_status||'COD pending'}{o.refunded_total_paise?` · Refunded ${money(o.refunded_total_paise)}`:''}</p>}
      {role==='customer'&&<><Button size="sm" variant="ghost" disabled={w.busy} onClick={()=>void w.work(async()=>{const value=await live<typeof detail[string]>(commerce+'/orders/'+o.order_id);setDetail(d=>({...d,[o.order_id]:value}))})}><Tr>View order items</Tr></Button>{detail[o.order_id]?.items.map((x,j)=><p className={small} key={j}>{x.product_name||x.product_id.slice(0,8)} · {x.store_name||'Store'} · {x.quantity} {x.unit_type} · {money(x.total_paise)}</p>)}</>}<div className="flex flex-wrap gap-2">
        {role==='owner'&&o.status==='reserved'&&o.store_id&&o.delivery_status&&o.delivery_status!=='cancelled'&&<Button disabled={w.busy} onClick={()=>action('/orders/'+o.order_id+'/stores/'+o.store_id+'/prepare')}><Tr>Mark store prepared</Tr></Button>}
        {role==='customer'&&['reserved','prepared'].includes(o.status)&&!o.delivery_status&&onResume&&<Button variant="secondary" disabled={w.busy} onClick={()=>onResume(o.order_id)}><Tr>Resume delivery confirmation</Tr></Button>}
        {role==='customer'&&['reserved','prepared'].includes(o.status)&&<Button variant="danger" disabled={w.busy} onClick={()=>{if(window.confirm(t("Cancel this order and release reserved stock?")))action('/orders/'+o.order_id+'/cancel')}}><Tr>Cancel order</Tr></Button>}
        {role==='customer'&&o.delivery_status==='arrived'&&<Button disabled={w.busy} onClick={()=>{if(window.confirm(t("Confirm that all groceries were received and the stated COD amount was paid?")))action('/orders/'+o.order_id+'/confirm-receipt')}}><Tr>Confirm receipt and cash payment</Tr></Button>}
      </div>
    </div>)}
  </Section>
}
function Customer(){
  const {t}=usePortalLocale();
  const w=useWork(),online=useOnlineStatus();
  const cache=useRef(new CatalogueCache());
  const [catalogueAt,setCatalogueAt]=useState<number|null>(null),[cached,setCached]=useState(false);
  const [q,setQ]=useState(''),[catalogue,setCatalogue]=useState<Product[]>([]),[cart,setCart]=useState<Record<string,{product:Product;qty:string}>>({});
  const [mode,setMode]=useState<'text'|'cart'>('text'),[text,setText]=useState(''),[language,setLanguage]=useState('en'),[strategy,setStrategy]=useState('cheapest');
  const [lat,setLat]=useState(''),[lon,setLon]=useState(''),[budget,setBudget]=useState(''),[address,setAddress]=useState('');
  const [bindings,setBindings]=useState<Record<string,string>>({}),[proposal,setProposal]=useState<Proposal|null>(null);
  const [reserved,setReserved]=useState(''),[quote,setQuote]=useState<{delivery_fee_paise:number;payable_paise:number}|null>(null),[done,setDone]=useState(false),[orderVersion,setOrderVersion]=useState(0);
  const [allowLLM,setAllowLLM]=useState(false);
  const invalidate=()=>{setProposal(null)};
  const search=async()=>{
    const query=q;
    try{
      if(!navigator.onLine)throw new TypeError('Offline');
      const snapshot=cache.current.put(query,await live<Product[]>('/shopping/catalogue?q='+encodeURIComponent(query)));
      setCatalogue(snapshot.products);setCatalogueAt(snapshot.fetchedAt);setCached(false);
    }catch(e){
      if(!(e instanceof TypeError))throw e;
      const snapshot=cache.current.get(query);
      setCatalogue(snapshot?.products||[]);setCatalogueAt(snapshot?.fetchedAt||null);setCached(true);
      if(!snapshot)w.setNotice('No recent cached results for this search. Reconnect to search the live catalogue.');
    }
  };
  useEffect(()=>{void w.work(search)},[]);
  const build=()=>void w.work(async()=>{
    setProposal(null);
    const loc=coordinates(lat,lon);
    const amount=budget.trim()?Math.round(Number(budget)*100):undefined;
    if(amount!==undefined&&(!Number.isSafeInteger(amount)||amount<=0))throw new Error('Enter a positive budget.');
    const payload=mode==='text'?{text,language,product_bindings:bindings,allow_local_llm:allowLLM}:{items:Object.values(cart).map(({product,qty})=>({product_id:product.id,quantity_milli:Math.round(Number(qty)*1000),unit_type:product.unit_type}))};
    const result=await live<Proposal>('/shopping/proposal','POST',{...payload,...loc,budget_paise:amount,strategy});
    setProposal(result);
  });
  const reserve=()=>void w.work(async()=>{
    if(!proposal?.checkout_items?.length||!proposal.session_id||!proposal.revision)throw new Error('Generate a valid proposal first.');
    const result=await live<Proposal & {order_id?:string;order_status?:string}>('/shopping/sessions/'+proposal.session_id+'/approve','POST',{revision:proposal.revision});
    if(result.status==='reserved'&&result.order_id&&(!result.order_status||result.order_status==='reserved')){
      setReserved(result.order_id);setQuote(null);setDone(false);setOrderVersion(v=>v+1);
    }else if(result.status==='reserved'){invalidate();setOrderVersion(v=>v+1);w.setNotice('This order already exists. Check order history.')}
    else{setProposal(result);w.setNotice('Stock or price changed. No new reservation was created; review the refreshed proposal.')}

  });
  const getQuote=()=>void w.work(async()=>{setQuote(await live(commerce+'/orders/'+reserved+'/delivery-quote','POST',coordinates(lat,lon)))});
  const confirm=()=>void w.work(async()=>{
    if(!quote)throw new Error('Review delivery quote first.');
    await live(commerce+'/orders/'+reserved+'/confirm-delivery-quote','POST',{...coordinates(lat,lon),address,expected_fee_paise:quote.delivery_fee_paise});
    setDone(true);setOrderVersion(v=>v+1);w.setNotice('Delivery confirmed. Awaiting merchant preparation and assignment.');
  });
  return <div className="grid xl:grid-cols-[minmax(0,1.25fr)_minmax(0,1fr)] gap-5">
    <div className="space-y-5"><Section title="Intelligent grocery shopping">
      <Feedback {...w}/>
      <Household cart={cart} language={language} disabled={!!reserved||w.busy} onCart={c=>{setCart(c);setMode('cart');invalidate()}} onText={(s,l)=>{setText(s);setLanguage(l);setBindings({});setMode('text');invalidate()}}/>
      <div className="flex gap-2"><Button variant={mode==='text'?'primary':'secondary'} disabled={!!reserved} onClick={()=>{setMode('text');invalidate()}}><Tr>AI shopping</Tr></Button><Button variant={mode==='cart'?'primary':'secondary'} disabled={!!reserved} onClick={()=>{setMode('cart');invalidate()}}><Tr>Catalogue cart</Tr></Button></div>
      <LocationFields lat={lat} lon={lon} setLat={v=>{setLat(v);invalidate()}} setLon={v=>{setLon(v);invalidate()}} disabled={!!quote||done||w.busy}/><AddressBook lat={lat} lon={lon} address={address} disabled={!!reserved||w.busy} onSelect={a=>{setLat(String(a.latitude));setLon(String(a.longitude));setAddress(a.address);invalidate()}}/>
      <div className="grid sm:grid-cols-2 gap-3"><Field label="Budget in rupees (optional)"><input className={field} type="number" min="1" step=".01" value={budget} disabled={!!reserved||w.busy} onChange={e=>{setBudget(e.target.value);invalidate()}}/></Field>
      <Field label="Optimization strategy"><select className={field} value={strategy} disabled={!!reserved||w.busy} onChange={e=>{setStrategy(e.target.value);invalidate()}}>{['cheapest','fastest','balanced','single_store'].map(s=><option key={s}>{s}</option>)}</select></Field></div>
      {mode==='text'?<><Field label="Shopping language"><select className={field} value={language} disabled={!!reserved||w.busy} onChange={e=>{setLanguage(e.target.value);setBindings({});invalidate()}}><option value="en">English</option><option value="kn">ಕನ್ನಡ</option><option value="hi">हिन्दी</option><option value="te">తెలుగు</option></select></Field><Field label="Shopping request"><textarea className={field} rows={3} value={text} disabled={!!reserved||w.busy} onChange={e=>{setText(e.target.value);setBindings({});invalidate()}} placeholder={t("2 kg rice and 1 litre oil")}/></Field><label className="flex gap-2 text-sm"><input type="checkbox" checked={allowLLM} disabled={!!reserved||w.busy} onChange={e=>{setAllowLLM(e.target.checked);invalidate()}}/>Allow optional local AI rewrite if the grammar cannot understand my request</label><VoiceInput language={language} disabled={!!reserved||w.busy} onTranscript={t=>{setText(t.text);if(['en','kn','hi','te'].includes(t.language))setLanguage(t.language);setBindings({});invalidate();w.setNotice('Review and edit the transcript, then generate a basket.')}}/><Button variant="ghost" size="sm" disabled={!text.trim()} onClick={()=>{if(!speakLocal(text,language))window.alert(t("No matching offline system voice installed."))}}><Tr>Read request aloud</Tr></Button><p className={small}>Alias-assisted multilingual text baseline; unknown words and unsupported brands need clarification.</p></>:
      <><Discovery lat={lat} lon={lon} budget={budget} disabled={!!reserved||w.busy} onAdd={p=>{setCart(c=>({...c,[p.id]:{product:p,qty:c[p.id]?.qty||'1'}}));invalidate()}}/><div className="flex gap-2"><input aria-label={t("Search catalogue")} className={field} value={q} onChange={e=>setQ(e.target.value)}/><Button variant="secondary" onClick={()=>void w.work(search)} disabled={w.busy}><Tr>Search</Tr></Button></div>
      {(cached||!online)&&<p role="status" className="text-sm text-amber-800">Cached product names only — availability and prices are not live. {catalogueAt?new Date(catalogueAt).toLocaleTimeString():''} Reconnect and search again.</p>}
      {catalogue.map(p=><div key={p.id} className="flex gap-2 items-center border-b pb-2"><div className="flex-1"><p className="text-sm font-medium">{p.name}</p><p className={small}>{p.brand} · {p.unit_type}</p></div><Button size="sm" variant="secondary" disabled={!!reserved||w.busy} onClick={()=>{setCart(c=>({...c,[p.id]:{product:p,qty:c[p.id]?.qty||'1'}}));invalidate()}}><Tr>Add</Tr></Button></div>)}
      {!catalogue.length&&<p className={small}>No catalogue results. Hosted catalogue needs seed or merchant stock.</p>}
      {Object.values(cart).map(({product,qty})=><div key={product.id} className="grid grid-cols-[1fr_100px_auto] gap-2 items-center"><span className="text-sm">{product.name} ({product.unit_type})</span><input className={field} aria-label={product.name+' quantity'} type="number" min=".001" step=".001" value={qty} disabled={!!reserved||w.busy} onChange={e=>{setCart(c=>({...c,[product.id]:{product,qty:e.target.value}}));invalidate()}}/><Button variant="ghost" disabled={!!reserved||w.busy} onClick={()=>{setCart(c=>{const n={...c};delete n[product.id];return n});invalidate()}}><Tr>Remove</Tr></Button></div>)}</>}
      <Button disabled={!online||w.busy||!!reserved||(mode==='text'?!text.trim():!Object.keys(cart).length)} onClick={build}><Tr>Generate live basket</Tr></Button>
      {proposal&&<div className="space-y-3 border-t pt-4"><p className="font-medium">{proposal.status.replaceAll('_',' ')}</p><p className="text-sm">{proposal.message}</p>{proposal.intent?.clarification?.map((s,i)=><p className="text-sm" key={i}>{s}</p>)}{proposal.intent_draft&&<div className="border rounded-lg p-2 space-y-2"><p className="text-sm">Unverified AI rewrite: {proposal.intent_draft.normalized_request}</p><Button size="sm" variant="secondary" disabled={w.busy} onClick={()=>{if(window.confirm(t("Check that the rewrite preserves every product, quantity and budget. Use it as editable text?"))){setText(proposal.intent_draft!.normalized_request);setLanguage(proposal.intent_draft!.language);setBindings({});invalidate()}}}><Tr>Use editable draft</Tr></Button></div>}
        {Object.entries(proposal.choices||{}).map(([name,options])=><Field key={name} label={'Choose '+name}><select className={field} value={bindings[name]||''} disabled={w.busy} onChange={e=>setBindings(b=>({...b,[name]:e.target.value}))}><option value=""><Tr>Select exact SKU</Tr></option>{options.map(p=><option value={p.id} key={p.id}>{p.name} · {p.brand} · {p.unit_type}</option>)}</select>{!options.length&&<p className={small}>No matching SKU; use catalogue cart.</p>}</Field>)}
        {proposal.basket?.items?.map((p,i)=><div key={i} className="text-sm flex justify-between gap-3"><span>{catalogue.find(x=>x.id===p.product_id)?.name||p.product_id.slice(0,8)} · {p.store_name} · {p.quantity_milli/1000} {p.unit_type}</span><span>{money(p.price_paise)}</span></div>)}
        {proposal.basket?.total_paise!=null&&<><p className="font-semibold">Estimated total {money(proposal.basket.total_paise)} (delivery {money(proposal.basket.delivery_paise)})</p><p className={small}>ETA {proposal.basket.estimated_eta_minutes} min; straight-line estimate, not a guaranteed road ETA.</p></>}
        {proposal.status==='customer_approval_required'&&<Button variant="ghost" size="sm" onClick={()=>{const s:Record<string,string>={en:'Review the products and total before confirming.',kn:'ದೃಢೀಕರಿಸುವ ಮೊದಲು ಉತ್ಪನ್ನಗಳು ಮತ್ತು ಒಟ್ಟು ಮೊತ್ತವನ್ನು ಪರಿಶೀಲಿಸಿ.',hi:'पुष्टि करने से पहले उत्पादों और कुल राशि की समीक्षा करें।',te:'నిర్ధారించే ముందు ఉత్పత్తులు మరియు మొత్తం ధరను పరిశీలించండి.'};if(!speakLocal(s[language],language))window.alert(t("No matching offline system voice installed."))}}><Tr>Read approval guidance</Tr></Button>}
        {proposal.status==='customer_approval_required'&&!reserved&&<Button disabled={!online||w.busy} onClick={reserve}><Tr>Approve basket and reserve stock</Tr></Button>}
        {proposal.session_id&&proposal.revision&&proposal.revision<3&&['customer_approval_required','unavailable'].includes(proposal.status)&&!reserved&&<Button size="sm" variant="secondary" disabled={!online||w.busy} onClick={()=>void w.work(async()=>setProposal(await live('/shopping/sessions/'+proposal.session_id+'/replan','POST',{revision:proposal.revision})))}><Tr>Refresh basket availability</Tr></Button>}<details><summary className="text-sm"><Tr>Agent execution trace</Tr></summary>{proposal.tool_calls?.map((c,i)=><p key={'call-'+i} className={small}>{c.tool_name} · {c.outcome} · {c.duration_ms} ms</p>)}{proposal.trace?.map((s,i)=><p key={i} className={small}>{s}</p>)}</details>
      </div>}
    </Section>
    {reserved&&<Section title="Confirm delivery and COD">
      <p className="text-sm">Reservation {reserved.slice(0,8)}. A reservation is not a completed order.</p>
      <Field label="Delivery address"><textarea className={field} value={address} disabled={done||w.busy} onChange={e=>setAddress(e.target.value)}/></Field>
      {!done&&<Button variant="secondary" disabled={!online||w.busy} onClick={getQuote}><Tr>Get confirmed fee</Tr></Button>}
      {quote&&<><p>Delivery {money(quote.delivery_fee_paise)} · Payable {money(quote.payable_paise)}</p>{!done&&<Button disabled={!online||w.busy||address.trim().length<5} onClick={confirm}><Tr>Approve charges and COD</Tr></Button>}</>}
      {done&&<p className="text-teal-800">Delivery confirmed. Track the order in order history.</p>}
      <Button variant="ghost" disabled={w.busy} onClick={()=>{setReserved('');setQuote(null);setDone(false);invalidate();setOrderVersion(v=>v+1)}}><Tr>Start another basket</Tr></Button>
    </Section>}</div>
    <div className="space-y-5"><Orders key={orderVersion} role="customer" onResume={id=>{setReserved(id);setQuote(null);setDone(false);invalidate()}}/><Notifications/></div>
  </div>
}
type Store={id:string;name:string;city:string;is_verified:boolean};
type Inventory={id:string;product_id:string;name:string;brand:string;unit_type:string;available_qty:string;reserved_qty:string;selling_price_paise:number;version:number};
type Analysis={recommendation_id:string|null;inventory_version:number;rounded_price_paise:number|null;forecast:number[];inventory:{order_quantity:string;low_stock:boolean;expiry_alert:boolean};pricing:{explanation:string[]};limitations:string[]};
function StockActions({actor,item,onSaved,onAnalyze}:{actor:string;item:Inventory;onSaved:()=>Promise<void>;onAnalyze:()=>void}){
  const {t}=usePortalLocale();
  const w=useWork(),[kind,setKind]=useState<'receive'|'offline-sale'>('receive'),[qty,setQty]=useState(''),[batch,setBatch]=useState(''),[cost,setCost]=useState(''),[expiry,setExpiry]=useState(''),[operationId,setOperationId]=useState(''),[history,setHistory]=useState<{id:string;operation:string;quantity_delta:string;created_at:string}[]>([]);
  const [voiceText,setVoiceText]=useState('');
  const draft=()=>void w.work(async()=>{const d=await live<{action:string;quantity:string|null}>('/language/stock-draft','POST',{text:voiceText,unit:item.unit_type});if(d.action==='check'){w.setNotice('On hand '+item.available_qty+' '+item.unit_type+'; reserved '+item.reserved_qty);return;}if(d.action==='reorder'){onAnalyze();return;}if(d.action==='receive'||d.action==='offline-sale'){setKind(d.action);setQty(d.quantity||'');setOperationId('');w.setNotice('Voice draft only. Review the selected SKU, quantity and batch details before confirming.')}});
  const submit=()=>void w.work(async()=>{
    if(!qty.trim()||Number(qty)<=0)throw new Error('Enter a positive quantity.');
    const id=operationId||crypto.randomUUID();
    const body:StockBody={operation_id:id,expected_version:item.version,quantity:qty};
    if(kind==='receive'){
      if(!batch.trim()||!cost.trim()||!Number.isFinite(Number(cost))||Number(cost)<0)throw new Error('Batch and cost are required.');
      Object.assign(body,{batch_code:batch,cost_price_paise:Math.round(Number(cost)*100),expiry_date:expiry||null});
    }else body.expected_unit_price_paise=item.selling_price_paise;
    await enqueue(actor,item.id,item.name,kind,body);
    setOperationId('');setQty('');
    w.setNotice('Draft saved locally; stock is unchanged until server confirmation.');
    if(navigator.onLine){const n=await sync(actor);if(n){await onSaved();w.setNotice('Server confirmed queued operations. Review queue for unresolved items.')}}
  });
  return <div className="rounded-lg border p-3 space-y-2"><Feedback {...w}/><div className="flex flex-wrap gap-2"><Button size="sm" variant={kind==='receive'?'primary':'secondary'} disabled={w.busy} onClick={()=>{setKind('receive');setOperationId('')}}><Tr>Receive stock</Tr></Button><Button size="sm" variant={kind==='offline-sale'?'primary':'secondary'} disabled={w.busy} onClick={()=>{setKind('offline-sale');setOperationId('')}}><Tr>Record offline sale</Tr></Button></div>
    <details><summary className="text-sm font-medium"><Tr>Voice stock command (selected product only)</Tr></summary><div className="space-y-2 mt-2"><VoiceInput disabled={w.busy} onTranscript={t=>setVoiceText(t.text)}/><Field label="Review command"><textarea className={field} value={voiceText} onChange={e=>setVoiceText(e.target.value)} placeholder={'add stock 2 '+item.unit_type}/></Field><Button size="sm" variant="secondary" disabled={w.busy||!voiceText.trim()} onClick={draft}><Tr>Interpret voice command</Tr></Button><p className={small}>This only fills a draft or reads current stock; no voice command changes inventory directly.</p></div></details><Field label={'Quantity ('+item.unit_type+')'}><input className={field} type="number" min=".001" step=".001" value={qty} disabled={w.busy} onChange={e=>{setQty(e.target.value);setOperationId('')}}/></Field>
    {kind==='receive'&&<><Field label="Batch code"><input className={field} value={batch} disabled={w.busy} onChange={e=>{setBatch(e.target.value);setOperationId('')}}/></Field><Field label="Cost per unit (rupees)"><input className={field} type="number" min="0" step=".01" value={cost} disabled={w.busy} onChange={e=>{setCost(e.target.value);setOperationId('')}}/></Field><Field label="Expiry date (if applicable)"><input className={field} type="date" value={expiry} disabled={w.busy} onChange={e=>{setExpiry(e.target.value);setOperationId('')}}/></Field></>}
    <Button disabled={w.busy} onClick={()=>{if(window.confirm(t("Confirm physical stock operation?")))submit()}}>Confirm {kind==='receive'?'receipt':'offline sale'}</Button>
    <Button variant="secondary" disabled={w.busy} onClick={()=>void w.work(async()=>setHistory(await live('/merchant/inventory/'+item.id+'/stock-history')))}><Tr>Stock history</Tr></Button>
    {history.map(h=><p className={small} key={h.id}>{h.operation} · {h.quantity_delta} · {new Date(h.created_at).toLocaleString()}</p>)}
  </div>
}
function Merchant({actor}:{actor:string}){
  const {t}=usePortalLocale();
  const w=useWork();
  const [stores,setStores]=useState<Store[]>([]),[store,setStore]=useState(''),[items,setItems]=useState<Inventory[]>([]),[selected,setSelected]=useState<Inventory|null>(null),[analysis,setAnalysis]=useState<Analysis|null>(null),[stockSelected,setStockSelected]=useState('');
  const [inventorySearch,setInventorySearch]=useState(''),[offset,setOffset]=useState(0);
  const [runs,setRuns]=useState<{id:string;agent_type:string;status:string;model_name:string;latency_ms:number}[]>([]);
  const list=(id:string,page=0,query=inventorySearch)=>live<Inventory[]>('/portal/merchant/stores/'+id+'/inventory?limit=50&offset='+page+'&q='+encodeURIComponent(query)).then(v=>{setItems(v);setOffset(page)});
  useEffect(()=>{void w.work(async()=>{const s=await live<Store[]>('/portal/merchant/stores');setStores(s);if(s.length){setStore(s[0].id);await list(s[0].id)}})},[]);
  const analyze=(item:Inventory)=>void w.work(async()=>{setSelected(item);setAnalysis(null);setAnalysis(await live('/merchant/inventory/'+item.id+'/analyze','POST'))});
  const decide=(decision:string)=>void w.work(async()=>{
    if(!selected||!analysis?.recommendation_id)return;
    await live('/merchant/inventory/'+selected.id+'/pricing-decision','POST',{recommendation_id:analysis.recommendation_id,expected_inventory_version:analysis.inventory_version,decision});
    setAnalysis(null);await list(store);w.setNotice('Pricing decision recorded.');
  });
  return <div className="grid xl:grid-cols-[minmax(0,1.25fr)_minmax(0,1fr)] gap-5"><div className="space-y-5">
    <Section title="Merchant inventory and AI intelligence"><Feedback {...w}/><OfflineQueue actor={actor} onSynced={async()=>{if(store)await list(store)}}/><p className={small}>Inventory is a snapshot; refresh after reconnecting. Offline drafts do not alter displayed quantities.</p>
      <CreateStore onCreated={async()=>setStores(await live<Store[]>('/portal/merchant/stores'))}/><Field label="Your store"><select aria-label={t("Your store")} className={field} value={store} disabled={w.busy} onChange={e=>{const id=e.target.value;setStore(id);setAnalysis(null);setStockSelected('');setItems([]);if(id)void w.work(()=>list(id))}}><option value=""><Tr>Select store</Tr></option>{stores.map(s=><option key={s.id} value={s.id}>{s.name} · {s.is_verified?'Verified':'Awaiting verification'}</option>)}</select></Field>
      {store&&<><MerchantOnboard key={store} storeId={store} onChanged={()=>list(store)}/><div className="flex flex-wrap gap-2"><input className={field} aria-label={t("Filter inventory")} placeholder={t("Find inventory by product or brand")} value={inventorySearch} onChange={e=>setInventorySearch(e.target.value)}/><Button variant="secondary" disabled={w.busy} onClick={()=>void w.work(()=>list(store))}><Tr>Refresh inventory</Tr></Button><Button size="sm" variant="secondary" disabled={w.busy||offset===0} onClick={()=>void w.work(()=>list(store,Math.max(0,offset-50)))}><Tr>Previous page</Tr></Button><Button size="sm" variant="secondary" disabled={w.busy||items.length<50} onClick={()=>void w.work(()=>list(store,offset+50))}><Tr>Next page</Tr></Button><span className={small}>Showing {items.length} from offset {offset}</span></div></>}
      {!items.length&&<p className={small}><Tr>No inventory returned.</Tr></p>}
      {items.map(i=><div className="border-b pb-3 space-y-1" key={i.id}><div className="flex justify-between gap-2"><div><p className="font-medium">{i.name}</p><p className={small}>{i.brand} · on hand {i.available_qty} {i.unit_type} · reserved {i.reserved_qty}</p><p className="text-sm">{money(i.selling_price_paise)}</p></div><div className="flex flex-wrap gap-2"><Button size="sm" disabled={w.busy} onClick={()=>analyze(i)}><Tr>Analyze</Tr></Button><Button size="sm" variant="secondary" disabled={w.busy} onClick={()=>setStockSelected(stockSelected===i.id?'':i.id)}><Tr>Stock actions</Tr></Button></div></div>{stockSelected===i.id&&<StockActions key={i.id} actor={actor} item={i} onAnalyze={()=>analyze(i)} onSaved={async()=>{setAnalysis(null);await list(store)}}/>}</div>)}
      {analysis&&<div className="bg-slate-50 p-4 rounded-lg space-y-2"><h3 className="font-semibold">{selected?.name} — AI recommendations</h3><p>Suggested replenishment: {analysis.inventory.order_quantity}</p><p>Expiry alert: {analysis.inventory.expiry_alert?'Yes':'No'}</p><p className="text-sm">Forecast: {analysis.forecast.map(x=>x.toFixed(2)).join(', ')}</p><p className="text-sm">Proposed price: {money(analysis.rounded_price_paise)}</p>{analysis.pricing.explanation.map((x,i)=><p key={i} className="text-sm">{x}</p>)}{analysis.limitations.map((x,i)=><p className={small} key={i}>{x}</p>)}{analysis.recommendation_id&&<div className="flex gap-2"><Button disabled={w.busy} onClick={()=>{if(window.confirm(t("Apply this price recommendation?")))decide('approve')}}><Tr>Approve price</Tr></Button><Button variant="secondary" disabled={w.busy} onClick={()=>decide('reject')}><Tr>Reject</Tr></Button></div>}</div>}
    </Section>
    {store&&<StoreAnalytics key={'analytics-'+store} storeId={store}/>}
    {store&&<ProactivePanel key={'intelligence-'+store} storeId={store} onStock={id=>{setStockSelected(id);setAnalysis(null)}}/>}
    {store&&<ShelfVision key={store} storeId={store} onStock={id=>{setStockSelected(id);setAnalysis(null)}}/>}
    <Section title="Agent execution history"><Button variant="secondary" disabled={w.busy} onClick={()=>void w.work(async()=>setRuns(await live('/portal/merchant/agent-runs')))}><Tr>Load history</Tr></Button>{runs.map(r=><p key={r.id} className="text-sm">{r.agent_type} · {r.model_name} · {r.status} · {r.latency_ms} ms</p>)}</Section>
  </div><div className="space-y-5"><Orders role="owner"/><Notifications/></div></div>
}
type Pickup={store_id:string;name:string;address:string;latitude:number;longitude:number;collected_at:string|null};
function Rider(){
  const {t}=usePortalLocale();
  const w=useWork();
  const [lat,setLat]=useState(''),[lon,setLon]=useState(''),[capacity,setCapacity]=useState('10'),[available,setAvailable]=useState(false);
  const [orders,setOrders]=useState<Order[]>([]),[pickups,setPickups]=useState<Record<string,Pickup[]>>({}),[cash,setCash]=useState<Record<string,string>>({});
  const reload=async()=>{const list=await live<Order[]>(commerce+'/orders');setOrders(list);const entries=await Promise.all(list.map(async o=>[o.order_id,await live<Pickup[]>('/portal/rider/orders/'+o.order_id+'/pickups')] as const));setPickups(Object.fromEntries(entries))};
  useEffect(()=>{void w.work(async()=>{const p=await live<{profile:{latitude:number;longitude:number;capacity_kg:string;available:boolean;updated_at:string}|null}>('/portal/rider/profile');if(p.profile){setLat(String(p.profile.latitude));setLon(String(p.profile.longitude));setCapacity(String(p.profile.capacity_kg));setAvailable(p.profile.available&&Date.now()-Date.parse(p.profile.updated_at)<1800000)}await reload()})},[]);
  const act=(id:string,path:string,body?:unknown)=>void w.work(async()=>{await live(commerce+'/orders/'+id+'/rider/'+path,'POST',body);await reload();w.setNotice('Delivery updated.')});
  return <div className="grid lg:grid-cols-[minmax(0,1fr)_minmax(0,1.3fr)] gap-5"><div className="space-y-5"><Section title="Rider availability">
    <Feedback {...w}/><LocationFields lat={lat} lon={lon} setLat={setLat} setLon={setLon} disabled={w.busy}/>
    <Field label="Vehicle capacity (kg)"><input className={field} type="number" min=".001" max="100" step=".001" value={capacity} onChange={e=>setCapacity(e.target.value)}/></Field>
    <label className="flex gap-2 items-center"><input type="checkbox" checked={available} onChange={e=>setAvailable(e.target.checked)}/><Tr>Available for delivery</Tr></label>
    <Button disabled={w.busy} onClick={()=>void w.work(async()=>{await live(commerce+'/rider/profile','PUT',{...coordinates(lat,lon),capacity_kg:capacity,available});w.setNotice('Availability saved.')})}><Tr>Update availability and location</Tr></Button>
  </Section><RiderHistory/><Notifications/></div><Section title="Assigned deliveries"><Button variant="secondary" disabled={w.busy} onClick={()=>void w.work(reload)}><Tr>Refresh assignments</Tr></Button>
    {!orders.length&&<p className={small}><Tr>No active assignments.</Tr></p>}
    {orders.map(o=><div key={o.order_id} className="border rounded-lg p-3 space-y-3"><p className="font-medium">{o.status.replaceAll('_',' ')} · {o.order_id.slice(0,8)}</p><p className="text-sm">{o.address} · COD {money(o.payable_paise)}</p>
      {o.route&&<div className="space-y-1">{o.route.batch_id&&<p className="text-xs font-medium">Batch {o.route.batch_id.slice(0,8)} · drop {o.route.drop_rank} of 2. Accept both orders before pickup. Settle the first before reporting the second. Estimates may change after cancellations.</p>}<p className={small}>{o.route.basis} · {o.route.distance_km??'—'} km · {o.route.estimated_travel_and_wait_minutes??'—'} min estimated</p>{o.route.fallback_reason&&<p className="text-xs text-amber-700">{o.route.fallback_reason}</p>}<ol className="list-decimal pl-5 text-sm">{o.route.stops.map(s=><li key={s.id}>{s.id==='rider'?'Start':s.id==='customer'?'Customer':(pickups[o.order_id]||[]).find(p=>p.store_id===s.id)?.name||s.id.slice(0,8)} · {s.arrival_min} min</li>)}</ol></div>}
      {o.status!=='assigned'&&o.route&&<RouteOverview points={[...(o.route.stops||[]).flatMap(s=>{const p=(pickups[o.order_id]||[]).find(p=>p.store_id===s.id);return p?[{id:p.store_id,label:p.name,latitude:p.latitude,longitude:p.longitude}]:s.id==='customer'&&o.latitude!=null&&o.longitude!=null?[{id:'customer',label:'Customer',latitude:o.latitude,longitude:o.longitude}]:[]})]}/>}{o.status==='assigned'&&<Button disabled={w.busy} onClick={()=>act(o.order_id,'accept')}><Tr>Accept delivery</Tr></Button>}
      {['assigned','accepted'].includes(o.status)&&<Button variant="secondary" disabled={w.busy} onClick={()=>act(o.order_id,'decline')}><Tr>Decline</Tr></Button>}
      {(pickups[o.order_id]||[]).map(p=><div key={p.store_id} className="border-t pt-2 space-y-1"><p className="text-sm">{p.name} · {p.address}</p>{p.collected_at?<p className={small}><Tr>Collected</Tr></p>:['accepted','picking_up'].includes(o.status)&&<Button size="sm" disabled={w.busy} onClick={()=>{if(window.confirm(t("Confirm all products from this store collected?")))act(o.order_id,'pickups/'+p.store_id)}}><Tr>Confirm pickup</Tr></Button>}</div>)}
      {o.status==='picked_up'&&<><Field label="Cash actually collected (rupees)"><input className={field} type="number" min="0" step=".01" value={cash[o.order_id]||''} onChange={e=>setCash(c=>({...c,[o.order_id]:e.target.value}))}/></Field><Button disabled={w.busy||!cash[o.order_id]} onClick={()=>{if(window.confirm(t("Report actual cash collected and arrival at destination?")))act(o.order_id,'arrive',{collected_paise:Math.round(Number(cash[o.order_id])*100)})}}><Tr>Report arrival and cash</Tr></Button></>}
      {o.status==='arrived'&&<p className={small}><Tr>Waiting for customer receipt confirmation.</Tr></p>}{['assigned','accepted','picking_up','picked_up','arrived'].includes(o.status)&&<Button size="sm" variant="secondary" disabled={w.busy} onClick={()=>{const reason=window.prompt('Describe the delivery incident. Do not include unnecessary personal information.');if(reason&&reason.trim().length>=5)void w.work(async()=>{await live(commerce+'/orders/'+o.order_id+'/incident','POST',{incident_id:crypto.randomUUID(),reason:reason.trim()});w.setNotice('Incident recorded; contact administrator. Stock and custody unchanged.')})}}><Tr>Report incident</Tr></Button>}
    </div>)}</Section></div>
}
function Admin(){
  const {t}=usePortalLocale();
  const [batchIds,setBatchIds]=useState(['','']),[batchRider,setBatchRider]=useState(''),[batchPlan,setBatchPlan]=useState<{status:string;notice:string;basis:string;estimated_minutes?:number;distance_km?:number;stops?:{id:string;arrival_min:number}[]}|null>(null);
  const w=useWork();
  const [limits,setLimits]=useState<Record<string,string>>({});
  const [incidents,setIncidents]=useState<{id:string;order_id:string;stage:string;reason:string}[]>([]);
  const [accessRequests,setAccessRequests]=useState<{id:string;full_name:string;email:string;requested_role:AccessRole;approval_requested_at_utc:string}[]>([]);
  const [overview,setOverview]=useState<{users:number;stores:number;orders:number;verified_stores:number;fresh_available_profiles:number}|null>(null);
  const [stores,setStores]=useState<Store[]>([]),[users,setUsers]=useState<Account[]>([]),[orders,setOrders]=useState<Order[]>([]),[loads,setLoads]=useState<Record<string,string>>({});
  const reload=async()=>{const [s,u,o,a]=await Promise.all([live<Store[]>('/portal/admin/stores'),live<Account[]>('/portal/admin/users'),live<Order[]>(commerce+'/orders'),live<typeof accessRequests>('/portal/admin/access-requests')]);setStores(s);setUsers(u);setOrders(o);setAccessRequests(a);setOverview(await live('/portal/admin/overview'))};
  const reviewAccess=(id:string,decision:'approve'|'reject')=>{
    const prompt=decision==='approve'?'Approve this account? It will be activated immediately.':'Decline this access request? The account will stay inactive.';
    if(!window.confirm(t(prompt)))return;
    void w.work(async()=>{await live('/portal/admin/access-requests/'+id+'/decision','POST',{decision});await reload();w.setNotice(decision==='approve'?'Account approved and activated.':'Access request declined; account remains inactive.')});
  };
  useEffect(()=>{void w.work(reload)},[]);
  return <div className="space-y-5"><Section title="Administration"><Feedback {...w}/><Button variant="secondary" disabled={w.busy} onClick={()=>void w.work(reload)}><Tr>Refresh overview</Tr></Button><div className="grid grid-cols-3 gap-3">{[['Users',overview?.users??'—'],['Stores',overview?.stores??'—'],['Orders',overview?.orders??'—']].map(([label,value])=><div className="rounded-lg bg-slate-100 p-3" key={label}><p className={small}>{label} (total)</p><p className="text-2xl font-semibold">{value}</p></div>)}</div></Section>
    <div className="grid lg:grid-cols-2 gap-5"><Section title="Store verification">{stores.map(s=><div key={s.id} className="flex gap-2 justify-between items-center border-b pb-2"><div><p className="font-medium">{s.name}</p><p className={small}>{s.city} · {s.is_verified?'Verified':'Unverified'}</p></div><Button size="sm" variant="secondary" disabled={w.busy} onClick={()=>{if(window.confirm('Change verification status for '+s.name+'?'))void w.work(async()=>{await live('/portal/admin/stores/'+s.id+'/verification','PUT',{verified:!s.is_verified});await reload()})}}>{s.is_verified?'Unverify':'Verify'}</Button></div>)}</Section>
    <Section title="Pending account approvals"><Button variant="secondary" disabled={w.busy} onClick={()=>void w.work(async()=>setAccessRequests(await live('/portal/admin/access-requests')))}><Tr>Refresh access requests</Tr></Button>{!accessRequests.length&&<p className={small}><Tr>No access requests are waiting.</Tr></p>}{accessRequests.map(request=><div className="flex flex-col gap-3 border-b py-3 sm:flex-row sm:items-center" key={request.id}><div className="min-w-0 flex-1"><p className="font-semibold">{request.full_name} <span className="font-normal text-slate-500">· <Tr>{request.requested_role==='owner'?'Merchant':request.requested_role==='delivery_partner'?'Delivery agent':'Administrator'}</Tr></span></p><p className={small}>{request.email}</p><p className={small}><Tr>Requested</Tr> · {new Date(request.approval_requested_at_utc).toLocaleString()}</p></div><div className="flex gap-2"><Button size="sm" disabled={w.busy} onClick={()=>reviewAccess(request.id,'approve')}><Tr>Approve account</Tr></Button><Button size="sm" variant="danger" disabled={w.busy} onClick={()=>reviewAccess(request.id,'reject')}><Tr>Decline request</Tr></Button></div></div>)}</Section>
    <Section title="User accounts">{users.map(u=><div className="flex flex-wrap items-center justify-between gap-2 border-b py-2" key={u.id}><div><p className="font-medium">{u.full_name} · {u.role}</p><p className={small}>{u.email}</p></div><span className={`rounded-full px-2.5 py-1 text-xs font-medium ${u.approval_status==='pending'?'bg-amber-100 text-amber-900':u.is_active?'bg-emerald-100 text-emerald-900':'bg-slate-100 text-slate-600'}`}><Tr>{u.approval_status==='pending'?'Pending approval':u.is_active?'Active':'Inactive'}</Tr></span></div>)}</Section></div>
    <ProvisionAccount onCreated={reload}/><ProactivePanel/>
    <Section title="Two-order batch dispatch"><p className={small}>Enter verified weights in Order dispatch below. Route limits default to 60 minutes. Preview is read-only; assignment requires separate confirmation and revalidation.</p>{batchIds.map((id,index)=><Field key={index} label={'Order '+(index+1)}><select className={field} value={id} onChange={e=>{setBatchIds(v=>v.map((x,i)=>i===index?e.target.value:x));setBatchPlan(null)}}><option value=""><Tr>Select prepared order</Tr></option>{orders.filter(o=>o.status==='prepared'&&o.delivery_status==='awaiting_assignment').map(o=><option key={o.order_id} value={o.order_id}>{o.order_id.slice(0,8)}</option>)}</select></Field>)}<Field label="Rider"><select className={field} value={batchRider} onChange={e=>{setBatchRider(e.target.value);setBatchPlan(null)}}><option value=""><Tr>Select rider</Tr></option>{users.filter(u=>u.role==='delivery_partner').map(u=><option key={u.id} value={u.id}>{u.full_name}</option>)}</select></Field><Button variant="secondary" disabled={w.busy||!batchRider||batchIds[0]===batchIds[1]||batchIds.some(id=>!id||!loads[id])} onClick={()=>void w.work(async()=>{setBatchPlan(null);setBatchPlan(await live(commerce+'/delivery/batch-preview','POST',{rider_id:batchRider,orders:batchIds.map(id=>({order_id:id,verified_load_kg:loads[id],max_minutes:limits[id]?Number(limits[id]):60}))}))})}><Tr>Preview feasibility</Tr></Button>{batchPlan?.status==='feasible'&&<Button disabled={w.busy||batchIds.some(id=>!id||!loads[id])} onClick={()=>{if(window.confirm(t("Assign both orders to this rider? Both must be accepted before pickups; first delivery must be settled before the second. The route is an estimate.")))void w.work(async()=>{await live(commerce+'/delivery/assign-batch','POST',{batch_id:crypto.randomUUID(),rider_id:batchRider,orders:batchIds.map(id=>({order_id:id,verified_load_kg:loads[id],max_minutes:limits[id]?Number(limits[id]):60}))});setBatchPlan(null);await reload();w.setNotice('Both orders assigned as a batch.')})}}><Tr>Confirm batch assignment</Tr></Button>}{batchPlan&&<div className="border rounded p-2 space-y-1"><p>{batchPlan.status.replaceAll('_',' ')} · {batchPlan.basis}</p>{batchPlan.estimated_minutes!==undefined&&<p>{batchPlan.estimated_minutes} min · {batchPlan.distance_km} km</p>}{batchPlan.stops?.map(s=><p className={small} key={s.id}>{s.id.slice(0,15)} · {s.arrival_min} min</p>)}<p className={small}>{batchPlan.notice}</p></div>}</Section>
    <Section title="Delivery incidents"><Button variant="secondary" disabled={w.busy} onClick={()=>void w.work(async()=>setIncidents(await live(commerce+'/delivery/incidents')))}><Tr>Load incident reports</Tr></Button>{incidents.map(i=><div key={i.id} className="border-b pb-2 space-y-1"><p className="text-sm">{i.order_id.slice(0,8)} · {i.stage} · {i.reason}</p>{['picking_up','picked_up','arrived'].includes(i.stage)&&orders.some(o=>o.order_id===i.order_id&&['picking_up','picked_up','arrived'].includes(o.delivery_status||''))&&<Button size="sm" variant="secondary" disabled={w.busy} onClick={()=>void w.work(async()=>{const base=commerce+'/orders/'+i.order_id;const stores=await live<{store_id:string;store_name:string}[]>(base+'/return-check');if(!stores.length)return;const order=orders.find(o=>o.order_id===i.order_id);const paid=order?.delivery_status==='arrived';const amount=Number(order?.payable_paise);if(paid&&(!Number.isSafeInteger(amount)||amount<=0))return;const evidence=await live<{reservation_id:string;quantity:string;unit_type:string;product_name:string;store_name:string;batch_code:string}[]>(base+'/return-batches');if(!evidence.length)return;const selection=window.prompt('All collected goods must be physically returned. Enter damaged quantities by batch number: e.g. 1:0.250,2:1. Leave blank if all goods sellable. '+evidence.map((s,j)=>(j+1)+'. '+s.store_name+' / '+s.product_name+' / '+s.batch_code+' ('+s.quantity+' '+s.unit_type+')').join('; '),'');if(selection===null)return;const damaged=selection.trim()?selection.split(',').map(x=>{const m=x.trim().match(/^(\d+)\s*:\s*(\d+(?:\.\d{1,3})?)$/);if(!m)throw new Error('Enter batch number:quantity');const item=evidence[Number(m[1])-1];if(!item||Number(m[2])<=0||Number(m[2])>Number(item.quantity))throw new Error('Invalid damaged quantity');return {reservation_id:item.reservation_id,quantity:m[2]}}):[];if(new Set(damaged.map(x=>x.reservation_id)).size!==damaged.length)throw new Error('Duplicate batch');if(!window.confirm('Verify every collected parcel physically returned. '+(damaged.length?'Confirm the exact damaged quantities are segregated and the remaining goods are physically returned and sellable. ':'Confirm all returned goods are sellable. ')+(paid?'Attest full cash of '+money(amount)+' was ALREADY physically returned to customer. This does not send money.':'Confirm no cash was received.')))return;const reason=window.prompt('Record return verification details (5–350 characters):');if(!reason||reason.trim().length<5||reason.trim().length>350)return;await live(base+'/cancel-returned','POST',{incident_id:i.id,resolution_id:crypto.randomUUID(),returned_store_ids:stores.map(s=>s.store_id),reason:reason.trim(),all_goods_sellable:damaged.length===0,damaged_quantities:damaged,damaged_goods_segregated:damaged.length>0,no_cash_collected:!paid,...(paid?{refunded_cash_paise:amount}:{})});await reload();setIncidents(await live(commerce+'/delivery/incidents'));w.setNotice('Verified return cancellation recorded. No payment was initiated.')})}><Tr>Record verified return and cancel</Tr></Button>}</div>)}<p className={small}>Before receipt: verify all collected parcels returned; exact segregated damaged quantities are written off, not restocked. Cash report requires full physical cash-return attestation. Missing goods or unverified batch custody remain manual.</p></Section><Section title="Completed COD refunds"><p className={small}>Record full or partial cash already returned; historical sales remain gross and stock is not automatically reintroduced. No payment is initiated.</p>{orders.filter(o=>o.status==='delivered'&&['collected','partially_refunded'].includes(o.payment_status||'')).map(o=><div className="border-b pb-2" key={o.order_id}><p className="text-sm">{o.order_id.slice(0,8)} · {money(o.payable_paise)}</p><Button size="sm" variant="secondary" disabled={w.busy} onClick={()=>void w.work(async()=>{const remaining=Number(o.payable_paise)-Number(o.refunded_total_paise||0);if(!Number.isSafeInteger(remaining)||remaining<=0)return;const entered=window.prompt('Cash already returned in rupees (maximum '+money(remaining)+'):',(remaining/100).toFixed(2));if(entered===null)return;if(!/^\d+(?:\.\d{1,2})?$/.test(entered.trim()))throw new Error('Enter a valid rupee amount');const [rupees,paise='']=entered.trim().split('.');const amount=Number(rupees)*100+Number(paise.padEnd(2,'0'));if(!Number.isSafeInteger(amount)||amount<=0||amount>remaining)throw new Error('Refund exceeds remaining balance');if(!window.confirm('Attest that '+money(amount)+' was ALREADY physically returned to the customer. No stock reentry and no money transfer by this system.'))return;const reason=window.prompt('Refund reason (5–350 characters):');if(!reason||reason.trim().length<5||reason.trim().length>350)return;await live(commerce+'/orders/'+o.order_id+'/record-refund','POST',{resolution_id:crypto.randomUUID(),refunded_cash_paise:amount,cash_already_returned:true,no_automatic_restock:true,reason:reason.trim()});await reload();w.setNotice('COD refund recorded; no payment initiated.')})}><Tr>Record cash refund</Tr></Button></div>)}</Section><Section title="Order dispatch">{orders.map(o=><div className="border rounded-lg p-3 space-y-2" key={o.order_id}><p className="font-medium">{o.order_id.slice(0,8)} · {o.status} · {o.delivery_status||'No delivery confirmation'}</p>{o.status==='prepared'&&['assigned','accepted'].includes(o.delivery_status||'')&&<Button variant="secondary" disabled={w.busy} onClick={()=>{const reason=window.prompt('Reason for release before pickup:');if(reason&&reason.trim().length>=5)void w.work(async()=>{await live(commerce+'/orders/'+o.order_id+'/release-assignment','POST',{reason:reason.trim()});await reload();w.setNotice('Assignment released. Select a new rider through dispatch.')})}}><Tr>Release for reassignment</Tr></Button>}{o.status==='prepared'&&o.delivery_status==='awaiting_assignment'&&<><Field label="Operator-verified parcel weight (kg)"><input className={field} type="number" min=".001" max="100" step=".001" value={loads[o.order_id]||''} onChange={e=>setLoads(l=>({...l,[o.order_id]:e.target.value}))}/></Field><Field label="Optional maximum estimated route minutes (1–1440)"><input className={field} type="number" min="1" max="1440" step="1" value={limits[o.order_id]||''} onChange={e=>setLimits(l=>({...l,[o.order_id]:e.target.value}))}/></Field><p className={small}>Route estimate from dispatch, including pickup service; not a guaranteed arrival time. Leave blank for no additional limit.</p><Button disabled={w.busy||!loads[o.order_id]||!!limits[o.order_id]&&(!Number.isInteger(Number(limits[o.order_id]))||Number(limits[o.order_id])<1||Number(limits[o.order_id])>1440)} onClick={()=>void w.work(async()=>{await live(commerce+'/orders/'+o.order_id+'/assign-rider','POST',{verified_load_kg:loads[o.order_id],...(limits[o.order_id]?{max_route_minutes:Number(limits[o.order_id])}:{})});await reload();w.setNotice('Rider assigned.')})}><Tr>Optimize and assign rider</Tr></Button></>}</div>)}</Section>
    <Notifications/>
  </div>
}
function Notifications(){
  const w=useWork(),[items,setItems]=useState<Notification[]>([]);
  const reload=()=>live<Notification[]>(commerce+'/notifications').then(setItems);
  useEffect(()=>{void w.work(reload)},[]);
  return <Section title="Notifications"><Feedback {...w}/><Button variant="secondary" disabled={w.busy} onClick={()=>void w.work(reload)}><Tr>Refresh notifications</Tr></Button>{!items.length&&<p className={small}><Tr>No notifications.</Tr></p>}{items.map(n=><div key={n.id} className="border-b pb-2 flex gap-2 items-center"><div className="flex-1"><p className="text-sm">{n.event.replaceAll('_',' ')}</p><p className={small}>{n.order_id.slice(0,8)} · {new Date(n.created_at).toLocaleString()}</p></div>{!n.read_at&&<Button size="sm" variant="ghost" disabled={w.busy} onClick={()=>void w.work(async()=>{await live(commerce+'/notifications/'+n.id+'/read','POST');await reload()})}><Tr>Mark read</Tr></Button>}</div>)}</Section>
}
export function LivePortal(){return <PortalLocale><LiveWorkspace/></PortalLocale>}
function LiveWorkspace(){
  const [account,setAccount]=useState<Account|null>(null),[loading,setLoading]=useState(!!liveToken()),[error,setError]=useState('');
  useEffect(()=>{let active=true;const expired=()=>{setAccount(null);setError('Session expired. Sign in again.')};window.addEventListener('rc-live-session-expired',expired);
    if(liveToken())live<Account>('/auth/me').then(u=>{if(active)setAccount(u)}).catch(e=>{if(active)setError(errorText(e))}).finally(()=>{if(active)setLoading(false)});
    return()=>{active=false;window.removeEventListener('rc-live-session-expired',expired)}
  },[]);
  return <div className="min-h-screen bg-slate-50 text-slate-900"><header className="border-b bg-white sticky top-0 z-10"><div className="max-w-7xl mx-auto px-4 py-3 flex flex-wrap gap-3 items-center justify-between"><div><p className="font-bold text-teal-800 text-lg">AI Powered Retail Connect</p><p className={small}><Tr>Live PostgreSQL workspace</Tr> · {account?account.role.replaceAll('_',' '):<Tr>Sign in</Tr>}</p></div><div className="flex flex-wrap gap-2 items-center"><LanguagePicker/><OfflineIndicator live/><PWAInstallButton/>{account?<><span className="text-sm">{account.full_name}</span><Button variant="secondary" onClick={()=>{void live('/auth/logout','POST').then(()=>{setLiveToken(null);setAccount(null);setError('')}).catch(()=>{setError('Server sign-out unavailable. Reconnect and retry, or close this tab to clear the local session.')})}}><Tr>Sign out</Tr></Button></>:null}<Link className="text-xs underline text-slate-600" to="/preview"><Tr>Legacy preview</Tr></Link></div></div></header>
    <main className="max-w-7xl mx-auto px-3 sm:px-4 py-6 space-y-4">{account&&<><PortalNav role={account.role}/><PasswordPanel key={account.id} onChanged={()=>{setAccount(null);setError('Password changed. Sign in again.')}}/></>}{error&&<p className="bg-amber-50 p-3 rounded-lg text-sm" role="alert">{error}</p>}{loading?<p><Tr>Checking session…</Tr></p>:!account?<Auth onLogin={u=>{setAccount(u);setError('')}}/>:account.role==='customer'?<Customer key={account.id}/>:account.role==='owner'?<Merchant key={account.id} actor={account.id}/>:account.role==='delivery_partner'?<Rider key={account.id}/>:account.role==='admin'?<Admin key={account.id}/>:<p>Staff portal requires administrator provisioning and scoped permissions; no privileged actions are available.</p>}</main>
  </div>
}
