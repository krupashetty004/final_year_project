import {useEffect, useState, type FormEvent} from 'react';
import {Camera,ImagePlus} from 'lucide-react';
import {Button} from './ui/Button';
import {live, money, upload} from '../lib/liveApi';
import {ListingPhoto} from './ListingPhoto';

const input='w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm';
const units=['pack','pcs','kg','g','l','ml'];
type Candidate={id:string;name:string;brand:string;mrp_paise:number;default_cost_paise:number;unit_type:string};
type Listing={id:string;notice:string};
const paise=(data:FormData,key:string)=>{
  const amount=String(data.get(key)??'').trim();
  if(!/^\d+(\.\d{1,2})?$/.test(amount))throw Error('Enter valid rupee amounts with up to two decimal places.');
  return Math.round(Number(amount)*100);
};
export function ProductListingForm({storeId,onChanged}:{storeId:string;onChanged:()=>Promise<void>}) {
  const [custom,setCustom]=useState(false),[query,setQuery]=useState(''),[candidates,setCandidates]=useState<Candidate[]>([]);
  const [selected,setSelected]=useState<Candidate|null>(null),[cost,setCost]=useState(''),[price,setPrice]=useState('');
  const [error,setError]=useState(''),[busy,setBusy]=useState(false),[saved,setSaved]=useState<Listing|null>(null),[imagePath,setImagePath]=useState<string|null>(null);
  const [photo,setPhoto]=useState<File|null>(null),[preview,setPreview]=useState('');
  useEffect(()=>{
    if(!photo){setPreview('');return}
    const url=URL.createObjectURL(photo);
    setPreview(url);
    return ()=>URL.revokeObjectURL(url);
  },[photo]);
  const path='/portal/merchant/stores/'+storeId;
  function choosePhoto(file?:File){
    if(!file||busy)return;
    if(!['image/jpeg','image/png','image/webp'].includes(file.type)||file.size>5*1024*1024){
      setError('Choose a JPEG, PNG or WebP photo up to 5 MB.');
      return;
    }
    setError('');setPhoto(file);
  }
  async function search(){
    setBusy(true);setError('');
    try{setCandidates(await live(path+'/unlisted-products?q='+encodeURIComponent(query)));setSelected(null)}
    catch(e){setError(e instanceof Error?e.message:'Catalogue search failed')}
    finally{setBusy(false)}
  }
  async function save(e:FormEvent<HTMLFormElement>){
    e.preventDefault();
    const data=new FormData(e.currentTarget);
    setBusy(true);setError('');
    try{
      const prices={cost_price_paise:paise(data,'cost'),selling_price_paise:paise(data,'price')};
      const quantity=String(data.get('quantity')??'').trim();
      const initial_stock=quantity?{operation_id:crypto.randomUUID(),expected_version:1,quantity,
        cost_price_paise:prices.cost_price_paise,batch_code:String(data.get('batch')||'Opening stock').trim(),
        expiry_date:data.get('expiry')||null}:undefined;
      if(!custom&&!selected)throw Error('Choose a catalogue product first.');
      const product=custom?{name:data.get('name'),brand:data.get('brand'),category:data.get('category'),
        unit_type:data.get('unit'),pack_size_value:data.get('size'),pack_size_unit:data.get('size-unit'),mrp_paise:paise(data,'mrp')}
        :{product_id:selected!.id};
      const result=await live<Listing>(path+(custom?'/new-product':'/inventory'),'POST',{...product,...prices,initial_stock});
      setSaved(result);
      if(photo){
        try{
          const savedPhoto=await upload<{image_path:string}>('/merchant/inventory/'+result.id+'/photo',photo,'PUT');
          setImagePath(savedPhoto.image_path);
        }catch{
          setError('The listing was saved. Upload the photo again below.');
        }finally{setPhoto(null)}
      }
      await onChanged();
    }catch(e){setError(e instanceof Error?e.message:'Listing could not be saved')}
    finally{setBusy(false)}
  }
  return <section className="space-y-4 rounded-2xl bg-white p-5 shadow-sm">
    <div className="flex flex-wrap items-center justify-between gap-2"><h2 className="text-lg font-bold">Add product</h2>{saved&&<Button variant="secondary" onClick={()=>{setSaved(null);setImagePath(null);setSelected(null);setCost('');setPrice('')}}>Add another product</Button>}</div>
    {error&&<p role="alert" className="text-sm text-red-700">{error}</p>}
    {saved?<><p role="status" className="text-sm text-emerald-800">{saved.notice}</p><ListingPhoto inventoryId={saved.id} imagePath={imagePath} onChanged={async path=>{
      setImagePath(path);
      await onChanged();
    }}/></>:<>
      <div className="flex flex-wrap gap-2"><Button variant={custom?'secondary':'primary'} onClick={()=>setCustom(false)}>Find in catalogue</Button><Button variant={custom?'primary':'secondary'} onClick={()=>{setCustom(true);setCost('');setPrice('')}}>Create new product</Button></div>
      {!custom&&<div className="grid gap-2">
        <form className="flex gap-2" onSubmit={e=>{e.preventDefault();void search()}}><input aria-label="Catalogue product search" className={input} placeholder="Product or brand" maxLength={120} value={query} onChange={e=>setQuery(e.target.value)}/><Button type="submit" disabled={busy}>Search</Button></form>
        <select aria-label="Catalogue product" className={input} value={selected?.id??''} onChange={e=>{const product=candidates.find(c=>c.id===e.target.value)??null;setSelected(product);setCost(product?String(product.default_cost_paise/100):'');setPrice(product?String(product.mrp_paise/100):'')}}><option value="">Choose a product</option>{candidates.map(c=><option key={c.id} value={c.id}>{c.name} · {c.brand}</option>)}</select>
      </div>}
      {(custom||selected)&&<form className="grid items-start gap-5 xl:grid-cols-[minmax(0,1fr)_260px]" onSubmit={e=>void save(e)}>
        <div className="space-y-5">
        {custom&&<fieldset className="grid gap-3 sm:grid-cols-2"><legend className="mb-2 font-semibold">Product information</legend>
          <label className="text-sm">Product name<input name="name" required maxLength={255} className={input}/></label>
          <label className="text-sm">Brand<input name="brand" required maxLength={120} className={input}/></label>
          <label className="text-sm">Category<select name="category" aria-label="Category" className={input}>{['Fruits and vegetables','Rice and grains','Dairy','Pulses and dals','Cooking oils','Spices','Snacks','Beverages','Packaged foods','Household essentials','Personal care'].map(c=><option key={c}>{c}</option>)}</select></label>
          <label className="text-sm">Selling unit<select name="unit" aria-label="Selling unit" className={input}>{units.map(u=><option key={u}>{u}</option>)}</select></label>
          <label className="text-sm">Package size<input name="size" type="number" min=".001" step=".001" required className={input}/></label>
          <label className="text-sm">Package unit<select name="size-unit" aria-label="Package unit" className={input}>{units.map(u=><option key={u}>{u}</option>)}</select></label>
        </fieldset>}
        <fieldset className="grid gap-3 sm:grid-cols-3"><legend className="mb-2 font-semibold">Pricing</legend>
          <label className="text-sm">Cost (₹)<input name="cost" type="number" min="0" step=".01" required value={cost} onChange={e=>setCost(e.target.value)} className={input}/></label>
          <label className="text-sm">Selling price (₹)<input name="price" type="number" min=".01" step=".01" required value={price} onChange={e=>setPrice(e.target.value)} className={input}/></label>
          {custom?<label className="text-sm">MRP (₹)<input name="mrp" type="number" min=".01" step=".01" required className={input}/></label>:<p className="text-sm">Catalogue MRP<br/><strong>{money(selected!.mrp_paise)}</strong></p>}
        </fieldset>
        <fieldset className="grid gap-3 sm:grid-cols-3"><legend className="mb-2 font-semibold">Opening stock</legend>
          <label className="text-sm">Quantity (optional)<input name="quantity" type="number" min=".001" step=".001" className={input}/></label>
          <label className="text-sm">Batch<input name="batch" maxLength={64} className={input}/></label>
          <label className="text-sm">Expiry date<input name="expiry" type="date" className={input}/></label>
        </fieldset>
        <Button type="submit" disabled={busy}>Save product</Button>
        </div>
        <aside onDragOver={e=>e.preventDefault()} onDrop={e=>{e.preventDefault();choosePhoto(e.dataTransfer.files[0])}} className="space-y-3 rounded-xl border border-dashed border-slate-300 bg-slate-50 p-4">
          <h3 className="font-semibold">Product photo</h3>
          {preview?<img alt="Product photo preview" src={preview} className="aspect-square w-full rounded-lg bg-white object-contain"/>:
            <div className="flex aspect-[3/2] items-center justify-center rounded-lg bg-white text-slate-400"><ImagePlus size={34} aria-hidden="true"/></div>}
          <p className="text-xs text-slate-600">Drag a photo here, upload a file or open your camera.</p>
          <div className="flex flex-wrap gap-2">
            <label className="relative cursor-pointer rounded-lg border bg-white px-2 py-2 text-xs font-semibold focus-within:ring-2 focus-within:ring-emerald-500">Upload image<input type="file" accept="image/jpeg,image/png,image/webp" className="absolute inset-0 cursor-pointer opacity-0" disabled={busy} onChange={e=>{choosePhoto(e.target.files?.[0]);e.target.value=''}}/></label>
            <label className="relative inline-flex cursor-pointer items-center gap-1 rounded-lg border bg-white px-2 py-2 text-xs font-semibold focus-within:ring-2 focus-within:ring-emerald-500"><Camera size={14}/> Take photo<input type="file" accept="image/jpeg,image/png,image/webp" capture="environment" className="absolute inset-0 cursor-pointer opacity-0" disabled={busy} onChange={e=>{choosePhoto(e.target.files?.[0]);e.target.value=''}}/></label>
            {photo&&<Button size="sm" type="button" variant="ghost" onClick={()=>setPhoto(null)}>Remove preview</Button>}
          </div>
        </aside>
      </form>}
    </>}
  </section>;
}
