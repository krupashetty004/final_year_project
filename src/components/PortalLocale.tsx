import {createContext,useContext,useEffect,useState,type ReactNode} from 'react';
import {languages,translate,type Language} from '../lib/portalTranslations';
export {languages,translate} from '../lib/portalTranslations';
const Locale=createContext<{language:Language;setLanguage:(l:Language)=>void;t:(key:string)=>string}>({language:'en',setLanguage:()=>{},t:k=>k});
export const usePortalLocale=()=>useContext(Locale);
export function PortalLocale({children}:{children:ReactNode}){
 const [language,setLanguage]=useState<Language>(()=>{try{const l=localStorage.getItem('rc-live-language');return languages.includes(l as Language)?l as Language:'en'}catch{return 'en'}});
 useEffect(()=>{try{localStorage.setItem('rc-live-language',language)}catch{}},[language]);
 return <Locale.Provider value={{language,setLanguage,t:k=>translate(k,language)}}><div lang={language}>{children}</div></Locale.Provider>
}
export function Tr({children}:{children:string}){const {t}=usePortalLocale();return <>{t(children)}</>}
export function LanguagePicker(){const {language,setLanguage,t}=usePortalLocale();return <select aria-label={t('Interface language')} className="rounded border px-2 py-2 text-sm" value={language} onChange={e=>setLanguage(e.target.value as Language)}>{languages.map((l,i)=><option key={l} value={l}>{['English','ಕನ್ನಡ','हिन्दी','తెలుగు'][i]}</option>)}</select>}
export const sectionId=(title:string)=>'live-'+title.toLowerCase().replace(/[^a-z0-9]+/g,'-').replace(/-$/,'');
const nav:Record<string,string[]>={customer:['Intelligent grocery shopping','Confirm delivery and COD','Order history','Notifications'],owner:['Merchant inventory and AI intelligence','Store analytics','Agent execution history','Store fulfillment','Notifications'],delivery_partner:['Rider availability','Assigned deliveries','Rider history','Notifications'],admin:['Administration','Store verification','User accounts','Provision account','Delivery incidents','Order dispatch','Notifications']};
export function PortalNav({role}:{role:string}){const {t}=usePortalLocale();return <nav aria-label={t("Workspace navigation")} className="flex flex-wrap gap-2 py-2">{(nav[role]||[]).map(title=><button type="button" key={title} className="rounded-full border border-slate-300 bg-white px-3 py-2 text-xs font-medium hover:bg-teal-50 focus-visible:outline-2 focus-visible:outline-teal-600" onClick={()=>{const el=document.getElementById(sectionId(title));if(el){el.scrollIntoView({block:'start'});el.focus({preventScroll:true})}}}>{t(title)}</button>)}</nav>}
