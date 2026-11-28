import {useEffect,useState} from 'react';
import {Card,CardHeader,CardContent} from './ui/Card';
import {Button} from './ui/Button';
import {liveUpload} from '../lib/liveApi';

type Candidate={product_id:string;inventory_id:string;name:string;brand:string;unit_type:string;score:number;barcode_match:boolean;text_score:number;visual_score:number};
type Detection={bbox:number[];detector_confidence:number|null;detector_class:number|null;ocr_text:string;barcodes:string[];candidates:Candidate[];unknown:boolean;warnings:string[]};
type Scan={width:number;height:number;detections:Detection[];detector_count:number;catalogue_count:number;truncated:boolean;notice:string};

export function ShelfVision({storeId}:{storeId:string}){
  const [file,setFile]=useState<File|null>(null),[url,setUrl]=useState(''),[result,setResult]=useState<Scan|null>(null),[busy,setBusy]=useState(false),[error,setError]=useState('');
  useEffect(()=>{if(!file){setUrl('');return}const next=URL.createObjectURL(file);setUrl(next);return()=>URL.revokeObjectURL(next)},[file]);
  async function scan(){
    if(!file||busy)return;
    setBusy(true);setResult(null);setError('');
    try{setResult(await liveUpload<Scan>('/merchant/vision/stores/'+storeId+'/scan',file))}
    catch(e){setError(e instanceof Error?e.message:'Vision inference unavailable')}
    finally{setBusy(false)}
  }
  return <Card><CardHeader><h2 className="text-lg font-semibold">Multimodal shelf recognition</h2></CardHeader><CardContent className="space-y-3">
    <p className="text-sm text-slate-600">Upload a shelf photo for local detector, OCR, barcode and visual matching. Candidate scores are not calibrated probabilities. Recognition does not update stock.</p>
    <label className="block text-sm">Shelf image (JPEG, PNG or WebP; max 8 MiB)<input type="file" accept="image/jpeg,image/png,image/webp" disabled={busy} className="block mt-1 w-full text-sm" onChange={e=>{const f=e.target.files?.[0];setResult(null);setError('');if(!f){setFile(null);return}if(f.size>8*1024*1024||!['image/jpeg','image/png','image/webp'].includes(f.type)){setFile(null);setError('Choose a supported image up to 8 MiB')}else setFile(f);e.target.value=''}}/></label>
    <Button disabled={!file||busy} onClick={()=>void scan()}>{busy?'Analyzing locally…':'Analyze shelf'}</Button>
    {error&&<p role="alert" className="text-sm text-red-700">{error}</p>}
    {url&&<div className="relative inline-block w-full overflow-hidden rounded-lg bg-slate-100"><img src={url} alt="Uploaded shelf" className="block w-full h-auto"/>{result?.detections.map((d,i)=><div key={i} className={'absolute border-2 '+(d.unknown?'border-amber-500':'border-teal-500')} style={{left:d.bbox[0]*100+'%',top:d.bbox[1]*100+'%',width:(d.bbox[2]-d.bbox[0])*100+'%',height:(d.bbox[3]-d.bbox[1])*100+'%'}}><span className="bg-slate-900 text-white text-xs px-1">{i+1}</span></div>)}</div>}
    {result&&<><p className="text-sm font-medium">{result.detections.length} visible regions analyzed · {result.catalogue_count} store SKUs</p>{result.truncated&&<p className="text-sm text-amber-700">Only the first eight detections were analyzed; use smaller shelf photos.</p>}{!result.detections.length&&<p className="text-sm">No regions detected. Try a clearer image or use manual inventory.</p>}
    {result.detections.map((d,i)=><div className="border rounded-lg p-3 space-y-2" key={i}><p className="font-medium">Region {i+1} · {d.unknown?'Unknown / ambiguous':'Candidate found — review required'}</p><p className="text-xs text-slate-500">Detector score: {d.detector_confidence?.toFixed(3)??'—'} · OCR: {d.ocr_text||'No text'}</p><p className="text-xs text-slate-500">Barcodes: {d.barcodes.join(', ')||'None'}</p>{d.candidates.map(c=><div className="border-t pt-2 text-sm" key={c.product_id}><p>{c.name} · {c.brand} ({c.unit_type})</p><p className="text-xs text-slate-500">Fusion {c.score.toFixed(3)} · OCR {c.text_score.toFixed(3)} · visual {c.visual_score.toFixed(3)}{c.barcode_match?' · exact barcode':''}</p></div>)}{d.warnings.map((w,j)=><p className="text-xs text-amber-700" key={j}>{w}</p>)}</div>)}
    <p className="text-sm text-slate-600">{result.notice} Use physical stock receipt or sale controls for confirmed quantities. Persistent review and correction queue are the next stage.</p></>}
  </CardContent></Card>
}
