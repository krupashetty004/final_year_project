import {Tr,usePortalLocale} from './PortalLocale';
import {useEffect,useState} from 'react';
import {Card,CardHeader,CardContent} from './ui/Card';
import {Button} from './ui/Button';
import {live,liveUpload,liveBlob} from '../lib/liveApi';

type Candidate={product_id:string;inventory_id:string;name:string;brand:string;unit_type:string;score:number;barcode_match:boolean;text_score:number;visual_score:number;pack_conflict?:boolean};
type Product={id:string;name:string;brand:string;unit_type:string;inventory_id:string};
type Detection={id:string;bbox:number[];detector_confidence:number|null;ocr_text:string;barcodes:string[];candidates:Candidate[];unknown:boolean;warnings:string[];owner_action:string;selected_product_id:string|null};
type Scan={upload_id:string;detections:Detection[];detector_count:number;truncated:boolean;notice:string;preview_retained:boolean};
type Summary={id:string;status:string;detected_count:number;created_at_utc:string;preview_retained:boolean};
type Reference={reference_id:string;name:string;provenance:string;embedding_model:string};
type Feedback={id:string;upload_id:string;owner_action:string;selected_name:string|null;image_eligible:boolean};
type ReviewMetrics={regions:number;reviewed:number;identity_labels:number;abstained:number;consented_feedback_regions:number;top1_review_agreement:number|null;top5_review_agreement:number|null;notice:string;truncated:boolean};
const input='w-full border rounded-lg p-2 text-sm';
function validImage(f:File){return f.size<=8*1024*1024&&['image/jpeg','image/png','image/webp'].includes(f.type)}
export function ShelfVision({storeId,onStock}:{storeId:string;onStock?:(inventoryId:string)=>void}){
  const {t}=usePortalLocale();
  const base='/merchant/vision/stores/'+storeId;
  const [file,setFile]=useState<File|null>(null),[preview,setPreview]=useState<Blob|null>(null),[url,setUrl]=useState(''),[result,setResult]=useState<Scan|null>(null);
  const [busy,setBusy]=useState(false),[error,setError]=useState(''),[notice,setNotice]=useState(''),[retain,setRetain]=useState(false);
  const [scans,setScans]=useState<Summary[]>([]),[products,setProducts]=useState<Product[]>([]),[refs,setRefs]=useState<Reference[]>([]),[feedback,setFeedback]=useState<Feedback[]>([]);
  const [metrics,setMetrics]=useState<ReviewMetrics|null>(null);
  const [choices,setChoices]=useState<Record<string,string>>({}),[notes,setNotes]=useState<Record<string,string>>({});
  const [refFile,setRefFile]=useState<File|null>(null),[refProduct,setRefProduct]=useState(''),[source,setSource]=useState(''),[consent,setConsent]=useState(false);
  useEffect(()=>{if(!preview){setUrl('');return}const next=URL.createObjectURL(preview);setUrl(next);return()=>URL.revokeObjectURL(next)},[preview]);
  async function work(fn:()=>Promise<void>){if(busy)return;setBusy(true);setError('');setNotice('');try{await fn()}catch(e){setError(e instanceof Error?e.message:'Vision request failed')}finally{setBusy(false)}}
  async function refresh(){const [s,p,r,f,m]=await Promise.all([live<Summary[]>(base+'/scans'),live<Product[]>(base+'/products'),live<Reference[]>(base+'/references'),live<Feedback[]>(base+'/feedback'),live<ReviewMetrics>(base+'/review-metrics')]);setScans(s);setProducts(p);setRefs(r);setFeedback(f);setMetrics(m)}
  useEffect(()=>{void work(refresh)},[storeId]);
  async function open(id:string){const s=await live<Scan>(base+'/scans/'+id);setResult(s);setPreview(s.preview_retained?await liveBlob(base+'/scans/'+id+'/preview'):null);setChoices({});setNotes({})}
  async function scan(){if(!file)return;const s=await liveUpload<Scan>(base+'/scan?retain_preview='+retain,file);setResult(s);setPreview(file);setChoices({});setNotes({});await refresh();setNotice('Scan saved. Review each region.')}
  async function decide(d:Detection,action:string){if(!result)return;const product_id=action==='rejected'?null:action==='confirmed'?d.candidates[0]?.product_id:choices[d.id];if(action!=='rejected'&&!product_id)throw Error('Select a product');await live(base+'/scans/'+result.upload_id+'/detections/'+d.id+'/review','POST',{action,product_id,notes:notes[d.id]||''});setResult(await live<Scan>(base+'/scans/'+result.upload_id));await refresh();setNotice('Identity review saved; no stock changed.')}
  return <Card><CardHeader><h2 className="text-lg font-semibold"><Tr>Shelf recognition and verified feedback</Tr></h2></CardHeader><CardContent className="space-y-4">
    <p className="text-sm text-slate-600"><Tr>Identity review is separate from physical stock. Upload only store images you have permission to use. Avoid faces and personal information.</Tr></p>
    {error&&<p role="alert" className="text-sm text-red-700">{error}</p>}{notice&&<p role="status" className="text-sm text-teal-700">{notice}</p>}
    <Button variant="secondary" disabled={busy} onClick={()=>void work(refresh)}><Tr>Refresh review queue</Tr></Button>
    <label className="block text-sm"><Tr>Shelf image (JPEG/PNG/WebP, 8 MiB max)</Tr><input type="file" accept="image/jpeg,image/png,image/webp" disabled={busy} className="block mt-1 w-full" onChange={e=>{const f=e.target.files?.[0];if(f&&validImage(f)){setFile(f);setPreview(f);setResult(null)}else{setFile(null);setError('Invalid image')}e.target.value=''}}/></label>
    <label className="flex gap-2 text-sm"><input type="checkbox" checked={retain} disabled={busy} onChange={e=>setRetain(e.target.checked)}/><Tr>Retain a sanitized preview for review and potential training feedback (optional)</Tr></label>
    <Button disabled={!file||busy} onClick={()=>void work(scan)}>{busy?'Working…':'Analyze and save scan'}</Button>
    <label className="block text-sm"><Tr>Saved scans</Tr><select className={input} value={result?.upload_id||''} disabled={busy} onChange={e=>{if(e.target.value)void work(()=>open(e.target.value))}}><option value=""><Tr>Select saved scan</Tr></option>{scans.map(s=><option key={s.id} value={s.id}>{new Date(s.created_at_utc).toLocaleString()} · {s.status} · {s.detected_count} regions</option>)}</select></label>
    {url&&<div className="relative w-full"><img src={url} alt="Shelf for review" className="block w-full h-auto"/>{result?.detections.map((d,i)=><div key={d.id} className={'absolute border-2 '+(d.unknown?'border-amber-500':'border-teal-500')} style={{left:d.bbox[0]*100+'%',top:d.bbox[1]*100+'%',width:(d.bbox[2]-d.bbox[0])*100+'%',height:(d.bbox[3]-d.bbox[1])*100+'%'}}><span className="bg-slate-900 text-white text-xs px-1">{i+1}</span></div>)}</div>}
    {result&&<><p className="text-sm">{result.detections.length} regions. {result.truncated?'Scan truncated; smaller shelf images recommended.':''}</p>
      {!url&&<p className="text-xs text-amber-700">No retained image; use evidence and your own physical verification.</p>}
      {result.preview_retained&&<Button variant="danger" size="sm" disabled={busy} onClick={()=>{if(window.confirm(t("Remove retained preview and withdraw image eligibility for training?")))void work(async()=>{await live(base+'/scans/'+result.upload_id+'/preview','DELETE');await open(result.upload_id);await refresh()})}}><Tr>Remove retained preview</Tr></Button>}
      {result.detections.map((d,i)=><div key={d.id} className="border rounded-lg p-3 space-y-2"><p className="font-medium">Region {i+1} · {d.owner_action} · {d.unknown?'Unknown / ambiguous':'Candidate found'}</p>
        <p className="text-xs">OCR: {d.ocr_text||'None'} · Barcodes: {d.barcodes.join(', ')||'None'}</p>
        {d.candidates.map(c=><p key={c.product_id} className="text-sm">{c.name} · heuristic {c.score.toFixed(3)} (text {c.text_score.toFixed(3)}, visual {c.visual_score.toFixed(3)}){c.pack_conflict?' · Pack size conflict — verify SKU':''}</p>)}
        {d.warnings.map((w,j)=><p key={j} className="text-xs text-amber-700">{w}</p>)}
        {d.owner_action==='pending'?<><label className="block text-sm"><Tr>Correct identity</Tr><select className={input} value={choices[d.id]||''} disabled={busy} onChange={e=>setChoices(c=>({...c,[d.id]:e.target.value}))}><option value=""><Tr>Choose actual SKU</Tr></option>{products.map(p=><option key={p.id} value={p.id}>{p.name} · {p.brand}</option>)}</select></label>
        <input className={input} aria-label={t("Review reason")} placeholder={t("Reason (required for correction)")} value={notes[d.id]||''} onChange={e=>setNotes(n=>({...n,[d.id]:e.target.value}))}/>
        <div className="flex flex-wrap gap-2">{!d.unknown&&d.candidates.length>0&&<Button size="sm" disabled={busy} onClick={()=>void work(()=>decide(d,'confirmed'))}><Tr>Confirm top match</Tr></Button>}<Button size="sm" disabled={busy||!choices[d.id]||!notes[d.id]?.trim()} onClick={()=>void work(()=>decide(d,'corrected'))}><Tr>Save correction</Tr></Button><Button size="sm" variant="secondary" disabled={busy} onClick={()=>void work(()=>decide(d,'rejected'))}><Tr>Reject region</Tr></Button></div></>:<><p className="text-sm">{products.find(p=>p.id===d.selected_product_id)?.name||'No selected product'}</p>{d.selected_product_id&&onStock&&products.find(p=>p.id===d.selected_product_id)&&<Button size="sm" variant="secondary" onClick={()=>onStock(products.find(p=>p.id===d.selected_product_id)!.inventory_id)}><Tr>Open physical stock actions</Tr></Button>}</>}
      </div>)}</>}
    <h3 className="font-semibold border-t pt-3"><Tr>Reference registration</Tr></h3><p className="text-xs">Use an independent clear photo of one known product. Registered reference vectors are used in future scans, not used as test data.</p>
    <select aria-label={t("Reference product")} className={input} value={refProduct} onChange={e=>setRefProduct(e.target.value)} disabled={busy}><option value=""><Tr>Select exact SKU</Tr></option>{products.map(p=><option key={p.id} value={p.id}>{p.name}</option>)}</select>
    <input aria-label={t("Reference image")} type="file" accept="image/jpeg,image/png,image/webp" disabled={busy} onChange={e=>{const f=e.target.files?.[0];if(f&&validImage(f))setRefFile(f);else{setRefFile(null);setError('Invalid reference image')}e.target.value=''}}/>
    <input className={input} aria-label={t("Source and permission")} placeholder={t("Photo source / licence or consent")} value={source} onChange={e=>setSource(e.target.value)}/>
    <label className="flex gap-2 text-sm"><input type="checkbox" checked={consent} onChange={e=>setConsent(e.target.checked)}/><Tr>I have permission to retain and use this reference image.</Tr></label>
    <Button disabled={busy||!refFile||!refProduct||!consent||source.trim().length<3} onClick={()=>void work(async()=>{if(!refFile)return;await liveUpload(base+'/references/'+refProduct+'?consent=true&provenance='+encodeURIComponent(source),refFile);setRefFile(null);await refresh();setNotice('Reference registered for future matching.')})}><Tr>Register reference</Tr></Button>
    {refs.map(r=><div className="border-b py-2 text-sm" key={r.reference_id}>{r.name} · {r.provenance}<Button className="ml-2" size="sm" variant="secondary" disabled={busy} onClick={()=>{if(window.confirm(t("Remove this reference and its vector?")))void work(async()=>{await live(base+'/references/'+r.reference_id,'DELETE');await refresh()})}}><Tr>Remove</Tr></Button></div>)}
    <h3 className="font-semibold border-t pt-3"><Tr>Active-learning candidate queue</Tr></h3><p className="text-xs">Reviewed corrections and unknowns are candidate labels, not automatically validated training data. No automatic model retraining.</p>
    {metrics&&<div className="rounded-lg border p-3 text-sm space-y-1"><p>Reviewed regions: {metrics.reviewed}/{metrics.regions} · Identity labels: {metrics.identity_labels} · Abstained: {metrics.abstained}</p><p>Top-1 merchant agreement: {metrics.top1_review_agreement===null?'Not enough labels':(metrics.top1_review_agreement*100).toFixed(1)+'%'} · Top-5: {metrics.top5_review_agreement===null?'Not enough labels':(metrics.top5_review_agreement*100).toFixed(1)+'%'}</p><p>Consented feedback: {metrics.consented_feedback_regions}{metrics.truncated?' · Latest 1000 regions only':''}</p><p className="text-xs text-slate-600">{metrics.notice}</p></div>}
    {feedback.map(f=><div key={f.id} className="text-sm border-b py-2">{f.owner_action} · {f.selected_name||'No label'} · {f.image_eligible?'Consent retained':'Metadata only'} <Button size="sm" variant="ghost" disabled={busy} onClick={()=>void work(()=>open(f.upload_id))}><Tr>Open scan</Tr></Button></div>)}
  </CardContent></Card>
}
