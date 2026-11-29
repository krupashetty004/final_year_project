import {useEffect, useState} from 'react';
import {Camera, ImagePlus} from 'lucide-react';
import {Button} from './ui/Button';
import {live, liveBlob, upload} from '../lib/liveApi';

const formats='image/jpeg,image/png,image/webp';

export function ListingPhoto({inventoryId,imagePath,onChanged}:{inventoryId:string;imagePath?:string|null;onChanged:(path:string|null)=>Promise<void>}) {
  const [file,setFile]=useState<File|null>(null),[preview,setPreview]=useState(''),[error,setError]=useState(''),[busy,setBusy]=useState(false);
  const [storedPreview,setStoredPreview]=useState('');
  useEffect(()=>{
    if(!file){setPreview('');return}
    const url=URL.createObjectURL(file);
    setPreview(url);
    return ()=>URL.revokeObjectURL(url);
  },[file]);
  useEffect(()=>{
    let used=true, url='';
    setStoredPreview('');
    if(imagePath)void liveBlob('/merchant/inventory/'+inventoryId+'/photo').then(blob=>{
      if(used){url=URL.createObjectURL(blob);setStoredPreview(url)}
    }).catch(()=>{if(used)setError('The saved photo preview is unavailable.')});
    return ()=>{used=false;if(url)URL.revokeObjectURL(url)};
  },[inventoryId,imagePath]);
  function select(next?:File) {
    if(!next||busy)return;
    setError('');
    if(!formats.split(',').includes(next.type)||next.size>5*1024*1024){
      setError('Choose a JPEG, PNG or WebP photo up to 5 MB.');return;
    }
    setFile(next);
  }
  async function save(remove=false) {
    setBusy(true);setError('');
    try {
      const path='/merchant/inventory/'+inventoryId+'/photo';
      const result=remove?(await live(path,'DELETE'),null):
        file?(await upload<{image_path:string}>(path,file,'PUT')).image_path:null;
      setFile(null);
      await onChanged(result);
    } catch(e){setError(e instanceof Error?e.message:'Photo could not be saved')}
    finally{setBusy(false)}
  }
  return <div className="space-y-3 rounded-xl border border-dashed border-slate-300 p-4" onDragOver={e=>e.preventDefault()} onDrop={e=>{e.preventDefault();select(e.dataTransfer.files[0])}}>
    {(preview||storedPreview)&&<img className="h-28 w-28 rounded-lg bg-slate-100 object-contain" src={preview||storedPreview} alt="Product photo preview"/>}
    <div className="flex flex-wrap gap-2">
      <label className="relative inline-flex cursor-pointer items-center gap-2 rounded-lg border bg-white p-2 text-sm focus-within:ring-2 focus-within:ring-emerald-500"><ImagePlus size={17}/> Upload image<input type="file" accept={formats} className="absolute inset-0 cursor-pointer opacity-0" disabled={busy} onChange={e=>{select(e.target.files?.[0]);e.target.value=''}}/></label>
      <label className="relative inline-flex cursor-pointer items-center gap-2 rounded-lg border bg-white p-2 text-sm focus-within:ring-2 focus-within:ring-emerald-500"><Camera size={17}/> Take photo<input type="file" accept={formats} capture="environment" className="absolute inset-0 cursor-pointer opacity-0" disabled={busy} onChange={e=>{select(e.target.files?.[0]);e.target.value=''}}/></label>
    </div>
    <p className="text-xs text-slate-500">Drag an image here, or use file upload if your camera is unavailable.</p>
    {error&&<p role="alert" className="text-sm text-red-700">{error}</p>}
    <div className="flex flex-wrap gap-2">
      {file&&<Button size="sm" disabled={busy} onClick={()=>void save()}>Save photo</Button>}
      {file&&<Button size="sm" variant="ghost" disabled={busy} onClick={()=>setFile(null)}>Discard preview</Button>}
      {imagePath&&<Button size="sm" variant="ghost" disabled={busy} onClick={()=>{if(confirm('Remove this listing photo?'))void save(true)}}>Remove photo</Button>}
    </div>
  </div>;
}
