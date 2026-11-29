import {useEffect, useRef, useState} from 'react';
import {Box, Droplet, Leaf, Milk, Minus, Plus, Wheat} from 'lucide-react';
import {catalogueImageUrl, money, type Product} from '../lib/liveApi';
import {Button} from './ui/Button';
import {Tr} from './PortalLocale';

export type GroceryItem=Product&{store_name?:string;distance_km?:number;unit_price_paise?:number;mrp_paise?:number;image_path?:string|null;image_is_illustrative?:boolean};

function ProductPicture({product}:{product:GroceryItem}) {
  const [broken,setBroken]=useState(false);
  const src=catalogueImageUrl(product.image_path);
  useEffect(()=>setBroken(false),[src]);
  const category=product.category.toLowerCase();
  const Icon=/rice|grain|pulses/.test(category)?Wheat:/dairy/.test(category)?Milk:/oil/.test(category)?Droplet:/vegetable|fruit/.test(category)?Leaf:Box;
  return <div className={`relative flex aspect-[4/3] items-center justify-center overflow-hidden rounded-xl ${category.includes('dairy')?'bg-sky-50':category.includes('oil')?'bg-amber-50':'bg-emerald-50'}`}>
    {src&&!broken?<img src={src} alt={product.name} loading="lazy" className="h-full w-full object-contain" onError={()=>setBroken(true)}/>:
      <Icon className="text-emerald-700/70" size={36} aria-hidden="true"/>}
    {src&&!broken&&product.image_is_illustrative&&<span className="absolute bottom-1 left-1 rounded bg-white/95 px-1.5 py-0.5 text-[10px] font-semibold text-slate-700">Ingredient illustration</span>}
  </div>;
}

function Price({product}:{product:GroceryItem}) {
  const current=product.unit_price_paise,mrp=product.mrp_paise;
  if(current==null)return <p className="text-xs text-slate-600"><Tr>Set your location for price</Tr></p>;
  return <div className="flex flex-wrap items-center gap-x-2 text-sm">
    <strong>{money(current)}</strong>
    {mrp!=null&&mrp>current&&<><del className="text-xs text-slate-500">{money(mrp)}</del><span className="text-xs font-semibold text-emerald-800">{Math.floor((mrp-current)*100/mrp)}% off</span></>}
  </div>;
}

type Props={products:GroceryItem[];quantities:Record<string,{qty:string}>;disabled:boolean;onQuantity:(p:GroceryItem,qty:number)=>void};
export function GroceryGrid({products,quantities,disabled,onQuantity}:Props) {
  const [category,setCategory]=useState(''),[brand,setBrand]=useState(''),[store,setStore]=useState('');
  const [max,setMax]=useState(''),[offersOnly,setOffersOnly]=useState(false),[sort,setSort]=useState('');
  const [selected,setSelected]=useState<GroceryItem|null>(null);
  const dialog=useRef<HTMLDialogElement>(null);
  useEffect(()=>{if(selected&&!dialog.current?.open)dialog.current?.showModal()},[selected]);
  const categories=[...new Set(products.map(p=>p.category))].sort();
  const brands=[...new Set(products.map(p=>p.brand))].sort();
  const stores=[...new Set(products.flatMap(p=>p.store_name?[p.store_name]:[]))].sort();
  const visible=products.filter(p=>(!categories.includes(category)||p.category===category)&&
    (!brands.includes(brand)||p.brand===brand)&&(!stores.includes(store)||p.store_name===store)&&
    (!max||(p.unit_price_paise!=null&&p.unit_price_paise<=Number(max)*100))&&
    (!offersOnly||(p.unit_price_paise!=null&&p.mrp_paise!=null&&p.unit_price_paise<p.mrp_paise)));
  if(sort==='price')visible.sort((a,b)=>(a.unit_price_paise??Infinity)-(b.unit_price_paise??Infinity));
  if(sort==='distance')visible.sort((a,b)=>(a.distance_km??Infinity)-(b.distance_km??Infinity));
  if(sort==='name')visible.sort((a,b)=>a.name.localeCompare(b.name));
  if(!products.length)return null;
  const select='min-w-0 rounded-lg border border-slate-300 bg-white p-2 text-sm';
  return <div className="space-y-4">
    <div className="flex flex-wrap items-center gap-2">
      <select aria-label="Sort products" className={select} value={sort} onChange={e=>setSort(e.target.value)}><option value="">Best match</option><option value="price">Price: low to high</option><option value="distance">Nearest store</option><option value="name">Product name</option></select>
      <details className="relative z-[2]"><summary className="cursor-pointer rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm">Filters</summary>
        <div className="absolute left-0 top-full mt-1 grid w-56 gap-2 rounded-xl border bg-white p-3 shadow-lg">
          <select aria-label="Category" className={select} value={categories.includes(category)?category:''} onChange={e=>setCategory(e.target.value)}><option value="">All categories</option>{categories.map(x=><option key={x}>{x}</option>)}</select>
          <select aria-label="Brand" className={select} value={brands.includes(brand)?brand:''} onChange={e=>setBrand(e.target.value)}><option value="">All brands</option>{brands.map(x=><option key={x}>{x}</option>)}</select>
          {!!stores.length&&<select aria-label="Store" className={select} value={stores.includes(store)?store:''} onChange={e=>setStore(e.target.value)}><option value="">All nearby stores</option>{stores.map(x=><option key={x}>{x}</option>)}</select>}
          <input aria-label="Maximum price in rupees" placeholder="Maximum price (₹)" className={select} min="1" type="number" value={max} onChange={e=>setMax(e.target.value)}/>
          <label className="text-sm"><input type="checkbox" checked={offersOnly} onChange={e=>setOffersOnly(e.target.checked)}/> Discounted products</label>
          <Button size="sm" variant="ghost" onClick={()=>{setCategory('');setBrand('');setStore('');setMax('');setOffersOnly(false)}}>Clear filters</Button>
        </div>
      </details>
      <p aria-live="polite" className="ml-auto text-xs text-slate-500">{visible.length} products</p>
    </div>
    {!visible.length&&<p className="text-sm text-slate-600">No products match these filters.</p>}
    <div className="grid grid-cols-2 gap-2 sm:grid-cols-3 sm:gap-3 lg:grid-cols-4 xl:grid-cols-5">
      {visible.map(product=>{
        const qty=Number(quantities[product.id]?.qty)||0;
        return <article key={product.id} className="flex min-w-0 flex-col gap-2 rounded-2xl border border-slate-200 bg-white p-2.5 sm:p-3">
          <button type="button" onClick={()=>setSelected(product)} className="min-w-0 flex-1 space-y-2 text-left">
            <ProductPicture product={product}/>
            <p className="break-words text-sm font-bold leading-5">{product.name}</p>
            <p className="text-xs text-slate-600">{product.brand} · {Number(product.pack_size_value)||1} {product.pack_size_unit||product.unit_type}</p>
          </button>
          <Price product={product}/>
          {product.store_name&&<p className="text-xs text-emerald-800">{product.store_name} · {product.distance_km} km</p>}
          {qty>0?<div className="flex items-center justify-between rounded-lg bg-emerald-50 text-sm">
            <button type="button" aria-label={`Decrease ${product.name} quantity`} className="p-2" disabled={disabled} onClick={()=>onQuantity(product,Math.max(0,qty-1))}><Minus size={16}/></button>
            <output>{qty}</output>
            <button type="button" aria-label={`Increase ${product.name} quantity`} className="p-2" disabled={disabled} onClick={()=>onQuantity(product,qty+1)}><Plus size={16}/></button>
          </div>:<Button size="sm" variant="secondary" disabled={disabled} onClick={()=>onQuantity(product,1)}><Plus size={15}/><Tr>Add to basket</Tr></Button>}
        </article>;
      })}
    </div>
    <dialog ref={dialog} onClose={()=>setSelected(null)} className="m-auto w-[min(92vw,28rem)] rounded-2xl p-5 shadow-xl backdrop:bg-slate-900/50" aria-labelledby="grocery-details-title">
      {selected&&<div className="space-y-3">
        <div className="flex items-start justify-between gap-3"><h2 id="grocery-details-title" className="text-xl font-bold">{selected.name}</h2><Button size="sm" variant="ghost" onClick={()=>dialog.current?.close()}>Close</Button></div>
        <ProductPicture product={selected}/>
        <p className="text-sm">{selected.brand} · {selected.category} · {Number(selected.pack_size_value)||1} {selected.pack_size_unit}</p>
        <Price product={selected}/>
        {selected.store_name&&<p className="text-sm">Available at {selected.store_name} · {selected.distance_km} km</p>}
        <Button disabled={disabled} onClick={()=>{onQuantity(selected,(Number(quantities[selected.id]?.qty)||0)+1);dialog.current?.close()}}><Tr>Add to basket</Tr></Button>
      </div>}
    </dialog>
  </div>;
}
