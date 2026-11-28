import {useState} from 'react';
import {Button} from './ui/Button';
import {live,setLiveToken} from '../lib/liveApi';
import {Tr,usePortalLocale} from './PortalLocale';
export function PasswordPanel({onChanged}:{onChanged:()=>void}){
 const {t}=usePortalLocale();
 const [current,setCurrent]=useState(''),[next,setNext]=useState(''),[busy,setBusy]=useState(false),[error,setError]=useState('');
 return <details className="rounded border bg-white p-3"><summary className="text-sm font-medium"><Tr>Account security</Tr></summary><form className="space-y-2 mt-2" onSubmit={e=>{e.preventDefault();if(busy||!window.confirm(t('Change password and revoke all sessions?')))return;setBusy(true);setError('');void live('/auth/password','POST',{current_password:current,new_password:next}).then(()=>{setCurrent('');setNext('');setLiveToken(null);onChanged()}).catch(e=>setError(e instanceof Error?e.message:'Password change failed')).finally(()=>setBusy(false))}}>
 <label className="block text-sm"><Tr>Current password</Tr><input type="password" autoComplete="current-password" required maxLength={72} className="block w-full rounded border p-2" value={current} onChange={e=>setCurrent(e.target.value)}/></label>
 <label className="block text-sm"><Tr>New password (12 characters minimum, 72 UTF-8 bytes maximum)</Tr><input type="password" autoComplete="new-password" required minLength={12} maxLength={72} className="block w-full rounded border p-2" value={next} onChange={e=>setNext(e.target.value)}/></label>
 {error&&<p role="alert" className="text-sm text-red-700">{error}</p>}<Button type="submit" disabled={busy}><Tr>Change password and sign out all sessions</Tr></Button></form></details>
}
