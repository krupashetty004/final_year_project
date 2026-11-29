import {Tr,usePortalLocale} from './PortalLocale';
import {useEffect,useRef,useState} from 'react';
import {Mic,Square} from 'lucide-react';
import {Button} from '../components/ui/Button';
import {liveUpload,type Transcript} from '../lib/liveApi';

const MAX=5*1024*1024;
const supported=['en','kn','hi','te'];
export function VoiceInput({language='auto',disabled=false,compact=false,onTranscript}:{language?:string;disabled?:boolean;compact?:boolean;onTranscript:(t:Transcript)=>void}){
  const {t}=usePortalLocale();
  const [recording,setRecording]=useState(false),[busy,setBusy]=useState(false),[error,setError]=useState(''),[audio,setAudio]=useState<Blob|null>(null);
  const recorder=useRef<MediaRecorder|null>(null),stream=useRef<MediaStream|null>(null),timer=useRef<ReturnType<typeof setTimeout>|null>(null),active=useRef(true),starting=useRef(false);
  const stop=()=>{if(timer.current)clearTimeout(timer.current);timer.current=null;if(recorder.current?.state==='recording')recorder.current.stop();};
  useEffect(()=>{active.current=true;return()=>{active.current=false;stop();stream.current?.getTracks().forEach(t=>t.stop());};},[]);
  async function start(){
    if(starting.current||disabled||busy)return;
    starting.current=true;setError('');setAudio(null);
    try{
      if(!navigator.mediaDevices?.getUserMedia||typeof MediaRecorder==='undefined')throw new Error('Microphone recording unavailable. Upload a short audio file instead.');
      const s=await navigator.mediaDevices.getUserMedia({audio:true});
      if(!active.current){s.getTracks().forEach(t=>t.stop());return;}
      stream.current=s;
      const r=new MediaRecorder(s);recorder.current=r;const chunks:Blob[]=[];
      r.ondataavailable=e=>{if(e.data.size)chunks.push(e.data)};
      r.onstop=()=>{s.getTracks().forEach(t=>t.stop());stream.current=null;if(active.current){setRecording(false);const blob=new Blob(chunks,{type:r.mimeType||'audio/webm'});if(blob.size>MAX)setError('Recording exceeds 5 MiB. Try a shorter clip.');else setAudio(blob)}};
      r.onerror=()=>{stop();s.getTracks().forEach(t=>t.stop());if(active.current)setError('Recording failed.')};
      r.start();setRecording(true);timer.current=setTimeout(stop,25000);
    }catch(e){stream.current?.getTracks().forEach(t=>t.stop());stream.current=null;if(active.current)setError(e instanceof Error?e.message:'Microphone permission unavailable');}
    finally{starting.current=false}
  }
  async function send(){
    if(!audio||busy||disabled)return;
    setBusy(true);setError('');
    try{const t=await liveUpload<Transcript>('/language/transcribe?language='+encodeURIComponent(language),audio);
      if(active.current){onTranscript(t);setAudio(null);if(!supported.includes(t.language))setError('Detected language is outside the supported set. Edit the transcript and select a language.')}
    }catch(e){if(active.current)setError(e instanceof Error?e.message:'Speech unavailable. Type the request.')}
    finally{if(active.current)setBusy(false)}
  }
  return <div className={compact?'flex items-center gap-1':'rounded-lg border border-slate-200 p-3 space-y-2'}>
    {!compact&&<p className="text-xs text-slate-600"><Tr>Record up to 25 seconds or upload audio up to 30 seconds / 5 MiB. Audio is sent to the project backend for local inference, not a paid speech API. Review the transcript before continuing.</Tr></p>}
    <div className="flex flex-wrap gap-2">
      {recording?<Button type="button" aria-label={compact?t('Stop recording'):undefined} title={compact?t('Stop recording'):undefined} variant="danger" size="sm" onClick={stop}>{compact?<Square size={16}/>:<Tr>Stop recording</Tr>}</Button>:<Button type="button" aria-label={compact?t('Record voice'):undefined} title={compact?t('Record voice'):undefined} variant="secondary" size="sm" disabled={disabled||busy} onClick={()=>void start()}>{compact?<Mic size={18}/>:<Tr>Record voice</Tr>}</Button>}
      {!compact&&<label className="text-xs text-slate-700"><Tr>Or upload audio</Tr><input className="block max-w-full text-xs" type="file" accept="audio/*,.m4a,.webm" disabled={recording||busy||disabled} onChange={e=>{const f=e.target.files?.[0];if(f){if(f.size>MAX){setError('Audio exceeds 5 MiB');setAudio(null)}else{setError('');setAudio(f)}}e.target.value=''}}/></label>}
    </div>
    {audio&&<div className="flex flex-wrap items-center gap-2">{!compact&&<p className="text-xs">{Math.ceil(audio.size/1024)} KiB ready</p>}<Button type="button" size="sm" disabled={disabled||busy} onClick={()=>void send()}>{t(busy?'Transcribing…':'Transcribe recording')}</Button><Button type="button" size="sm" variant="ghost" disabled={busy} onClick={()=>setAudio(null)}><Tr>Discard</Tr></Button></div>}
    {error&&<p role="alert" className="text-xs text-red-700">{error}</p>}
  </div>
}
export function speakLocal(text:string,lang:string){
  if(!('speechSynthesis' in window))return false;
  const synth=window.speechSynthesis;
  const voice=synth.getVoices().find(v=>v.localService&&v.lang.toLowerCase().split('-')[0]===lang);
  if(!voice)return false;
  synth.cancel();const utterance=new SpeechSynthesisUtterance(text);utterance.voice=voice;utterance.lang=voice.lang;synth.speak(utterance);return true;
}
