import {useEffect,useState} from 'react';
import {live,money} from '../lib/liveApi';
import {Button} from './ui/Button';

type Entry={id:string;name:string;brand:string;category:string;pack_size_value:string;pack_size_unit:string;mrp_paise:number;is_synthetic:boolean;listings:number};
export function AdminCatalogue(){
  const [query,setQuery]=useState(''),[items,setItems]=useState<Entry[]>([]),[error,setError]=useState(''),[busy,setBusy]=useState(false);
  async function search(value:string){
    setBusy(true);setError('');
    try{setItems(await live('/portal/admin/catalogue?q='+encodeURIComponent(value)))}
    catch(e){setError(e instanceof Error?e.message:'Could not load the catalogue')}
    finally{setBusy(false)}
  }
  useEffect(()=>{void search('')},[]);
  return <section className="space-y-4 rounded-2xl bg-white p-4 shadow-sm sm:p-6">
    <h2 className="text-xl font-bold">Product catalogue</h2>
    <form className="flex gap-2" onSubmit={e=>{e.preventDefault();void search(query)}}>
      <input aria-label="Search product catalogue" placeholder="Search product, brand or category" maxLength={120} value={query} onChange={e=>setQuery(e.target.value)} className="min-w-0 flex-1 rounded-lg border px-3 text-sm"/>
      <Button type="submit" disabled={busy}>Search</Button>
    </form>
    {error&&<p role="alert" className="text-red-700">{error}</p>}
    {busy?<p role="status">Loading catalogue…</p>:!items.length?<p className="text-sm text-slate-600">No matching products.</p>:
      <div className="overflow-x-auto"><table className="w-full min-w-[580px] text-left text-sm">
        <thead className="bg-slate-50 text-slate-600"><tr>{['Product','Category','Pack','MRP','Listings'].map(x=><th key={x} scope="col" className="p-3">{x}</th>)}</tr></thead>
        <tbody>{items.map(item=><tr key={item.id} className="border-b border-slate-100"><td className="p-3 font-semibold">{item.name}<div className="text-xs font-normal text-slate-500">{item.brand}{item.is_synthetic?' · Demo':''}</div></td><td className="p-3">{item.category}</td><td className="p-3">{item.pack_size_value} {item.pack_size_unit}</td><td className="p-3">{money(item.mrp_paise)}</td><td className="p-3">{item.listings}</td></tr>)}</tbody>
      </table></div>}
  </section>;
}
