import {createContext,useContext,useEffect,useState,type ReactNode} from 'react';
export const languages=['en','kn','hi','te'] as const;
type Language=typeof languages[number];
const dictionary:Record<string,[string,string,string]>={
 'Intelligent grocery shopping':['ಬುದ್ಧಿವಂತ ದಿನಸಿ ಖರೀದಿ','स्मार्ट किराना खरीदारी','తెలివైన కిరాణా కొనుగోలు'],
 'Order history':['ಆದೇಶಗಳ ಇತಿಹಾಸ','ऑर्डर का इतिहास','ఆర్డర్ చరిత్ర'],
 'Notifications':['ಸೂಚನೆಗಳು','सूचनाएँ','నోటిఫికేషన్లు'],
 'Confirm delivery and COD':['ವಿತರಣೆ ಮತ್ತು ನಗದು ಪಾವತಿ ದೃಢೀಕರಿಸಿ','डिलीवरी और नकद भुगतान की पुष्टि','డెలివరీ మరియు నగదు చెల్లింపు నిర్ధారించండి'],
 'Merchant inventory and AI intelligence':['ಅಂಗಡಿ ದಾಸ್ತಾನು ಮತ್ತು AI','दुकान का स्टॉक और AI','దుకాణ నిల్వలు మరియు AI'],
 'Store fulfillment':['ಅಂಗಡಿ ಆದೇಶ ನಿರ್ವಹಣೆ','दुकान के ऑर्डर','దుకాణ ఆర్డర్లు'],
 'Agent execution history':['ಏಜೆಂಟ್ ಕಾರ್ಯ ಇತಿಹಾಸ','एजेंट कार्य इतिहास','ఏజెంట్ పని చరిత్ర'],
 'Rider availability':['ವಿತರಣಾ ಪಾಲುದಾರ ಲಭ್ಯತೆ','डिलीवरी पार्टनर की उपलब्धता','డెలివరీ భాగస్వామి లభ్యత'],
 'Assigned deliveries':['ನಿಯೋಜಿತ ವಿತರಣೆಗಳು','सौंपी गई डिलीवरी','కేటాయించిన డెలివరీలు'],
 'Administration':['ಆಡಳಿತ','प्रशासन','పరిపాలన'],
 'Store verification':['ಅಂಗಡಿ ಪರಿಶೀಲನೆ','दुकान सत्यापन','దుకాణ ధృవీకరణ'],
 'User accounts':['ಬಳಕೆದಾರ ಖಾತೆಗಳು','उपयोगकर्ता खाते','వినియోగదారు ఖాతాలు'],
 'Delivery incidents':['ವಿತರಣಾ ಸಮಸ್ಯೆಗಳು','डिलीवरी की समस्याएँ','డెలివరీ సమస్యలు'],
 'Order dispatch':['ಆದೇಶ ವಿತರಣೆ ನಿಯೋಜನೆ','ऑर्डर भेजना','ఆర్డర్ పంపిణీ'],
 'Sign in':['ಲಾಗಿನ್','साइन इन','సైన్ ఇన్'],
 'Sign out':['ಲಾಗ್ ಔಟ್','साइन आउट','సైన్ అవుట్'],
 'Sign in to Retail Connect':['ರಿಟೇಲ್ ಕನೆಕ್ಟ್‌ಗೆ ಲಾಗಿನ್','रिटेल कनेक्ट में साइन इन','రిటైల్ కనెక్ట్‌లో సైన్ ఇన్'],
 'Create customer account':['ಗ್ರಾಹಕ ಖಾತೆ ರಚಿಸಿ','ग्राहक खाता बनाएँ','కస్టమర్ ఖాతా సృష్టించండి'],
 'Full name':['ಪೂರ್ಣ ಹೆಸರು','पूरा नाम','పూర్తి పేరు'],
 'Email':['ಇಮೇಲ್','ईमेल','ఈమెయిల్'],
 'Password':['ಗುಪ್ತಪದ','पासवर्ड','పాస్‌వర్డ్'],
 'Latitude':['ಅಕ್ಷಾಂಶ','अक्षांश','అక్షాంశం'],
 'Longitude':['ರೇಖಾಂಶ','देशांतर','రేఖాంశం'],
 'Use my location':['ನನ್ನ ಸ್ಥಳ ಬಳಸಿ','मेरी लोकेशन उपयोग करें','నా స్థానాన్ని ఉపయోగించండి'],
 'Shopping language':['ಖರೀದಿ ಭಾಷೆ','खरीदारी की भाषा','కొనుగోలు భాష'],
 'Shopping request':['ಖರೀದಿ ವಿನಂತಿ','खरीदारी अनुरोध','కొనుగోలు అభ్యర్థన'],
 'Budget in rupees (optional)':['ಬಜೆಟ್ ರೂಪಾಯಿಗಳಲ್ಲಿ (ಐಚ್ಛಿಕ)','बजट रुपये में (वैकल्पिक)','బడ్జెట్ రూపాయల్లో (ఐచ్ఛికం)'],
 'Optimization strategy':['ಆಯ್ಕೆ ವಿಧಾನ','अनुकूलन रणनीति','ఎంపిక విధానం'],
 'Delivery address':['ವಿತರಣಾ ವಿಳಾಸ','डिलीवरी का पता','డెలివరీ చిరునామా'],
 'Your store':['ನಿಮ್ಮ ಅಂಗಡಿ','आपकी दुकान','మీ దుకాణం'],
 'Vehicle capacity (kg)':['ವಾಹನ ಸಾಮರ್ಥ್ಯ (ಕೆಜಿ)','वाहन क्षमता (किग्रा)','వాహన సామర్థ్యం (కిలోలు)'],
 'AI shopping':['AI ಖರೀದಿ','AI खरीदारी','AI కొనుగోలు'],
 'Catalogue cart':['ಉತ್ಪನ್ನಗಳ ಬುಟ್ಟಿ','कैटलॉग कार्ट','కేటలాగ్ కార్ట్'],
 'Generate live basket':['ಖರೀದಿ ಬುಟ್ಟಿ ರಚಿಸಿ','लाइव बास्केट बनाएँ','లైవ్ బాస్కెట్ రూపొందించండి'],
 'Approve basket and reserve stock':['ಬುಟ್ಟಿ ಒಪ್ಪಿ ದಾಸ್ತಾನು ಕಾಯ್ದಿರಿಸಿ','बास्केट मंजूर करें और स्टॉक आरक्षित करें','బాస్కెట్ ఆమోదించి స్టాక్ రిజర్వ్ చేయండి'],
 'Refresh orders':['ಆದೇಶಗಳನ್ನು ನವೀಕರಿಸಿ','ऑर्डर रीफ्रेश करें','ఆర్డర్లను రిఫ్రెష్ చేయండి'],
 'Saved addresses':['ಉಳಿಸಿದ ವಿಳಾಸಗಳು','सहेजे गए पते','సేవ్ చేసిన చిరునామాలు'],
 'Store analytics':['ಅಂಗಡಿ ವಿಶ್ಲೇಷಣೆ','दुकान विश्लेषण','దుకాణ విశ్లేషణ'],
 'Rider history':['ವಿತರಣಾ ಇತಿಹಾಸ','डिलीवरी इतिहास','డెలివరీ చరిత్ర'],
 'Catalogue onboarding':['ಉತ್ಪನ್ನ ಸೇರ್ಪಡೆ','कैटलॉग में उत्पाद जोड़ें','కేటలాగ్‌లో ఉత్పత్తులు చేర్చండి'],
 'Create store':['ಅಂಗಡಿ ರಚಿಸಿ','दुकान बनाएँ','దుకాణం సృష్టించండి'],
 'Provision account':['ಖಾತೆ ರಚಿಸಿ','खाता बनाएँ','ఖాతా సృష్టించండి'],
 'Working…':['ಕಾರ್ಯನಿರತ…','कार्य जारी…','పని జరుగుతోంది…'],
 'Refresh inventory':['ದಾಸ್ತಾನು ನವೀಕರಿಸಿ','स्टॉक रीफ्रेश करें','స్టాక్ రిఫ్రెష్ చేయండి'],
 'Confirm receipt and cash payment':['ಸ್ವೀಕೃತಿ ಮತ್ತು ನಗದು ಪಾವತಿ ದೃಢೀಕರಿಸಿ','प्राप्ति और नकद भुगतान की पुष्टि','స్వీకరణ మరియు నగదు చెల్లింపు నిర్ధారించండి'],
 'Cancel order':['ಆದೇಶ ರದ್ದುಮಾಡಿ','ऑर्डर रद्द करें','ఆర్డర్ రద్దు చేయండి'],
 'Accept delivery':['ವಿತರಣೆ ಸ್ವೀಕರಿಸಿ','डिलीवरी स्वीकार करें','డెలివరీ అంగీకరించండి'],
 'Decline':['ತಿರಸ್ಕರಿಸಿ','अस्वीकार करें','తిరస్కరించండి'],
 'Confirm pickup':['ಪಿಕಪ್ ದೃಢೀಕರಿಸಿ','पिकअप की पुष्टि','పికప్ నిర్ధారించండి'],
 'Mark store prepared':['ಆದೇಶ ಸಿದ್ಧ ಎಂದು ಗುರುತಿಸಿ','दुकान का ऑर्डर तैयार चिह्नित करें','దుకాణ ఆర్డర్ సిద్ధంగా గుర్తించండి'],
 'Approve charges and COD':['ಶುಲ್ಕ ಮತ್ತು ನಗದು ಪಾವತಿ ಒಪ್ಪಿ','शुल्क और नकद भुगतान मंजूर करें','ఛార్జీలు మరియు నగదు చెల్లింపు ఆమోదించండి'],
};
export function translate(key:string,lang:Language){const index=languages.indexOf(lang)-1;return index>=0?dictionary[key]?.[index]||key:key}
const Locale=createContext<{language:Language;setLanguage:(l:Language)=>void;t:(key:string)=>string}>({language:'en',setLanguage:()=>{},t:k=>k});
export const usePortalLocale=()=>useContext(Locale);
export function PortalLocale({children}:{children:ReactNode}){
 const [language,setLanguage]=useState<Language>(()=>{try{const l=localStorage.getItem('rc-live-language');return languages.includes(l as Language)?l as Language:'en'}catch{return 'en'}});
 useEffect(()=>{try{localStorage.setItem('rc-live-language',language)}catch{}},[language]);
 return <Locale.Provider value={{language,setLanguage,t:k=>translate(k,language)}}><div lang={language}>{children}</div></Locale.Provider>
}
export function Tr({children}:{children:string}){const {t}=usePortalLocale();return <>{t(children)}</>}
export function LanguagePicker(){const {language,setLanguage}=usePortalLocale();return <select aria-label="Interface language" className="rounded border px-2 py-2 text-sm" value={language} onChange={e=>setLanguage(e.target.value as Language)}>{languages.map((l,i)=><option key={l} value={l}>{['English','ಕನ್ನಡ','हिन्दी','తెలుగు'][i]}</option>)}</select>}
export const sectionId=(title:string)=>'live-'+title.toLowerCase().replace(/[^a-z0-9]+/g,'-').replace(/-$/,'');
const nav:Record<string,string[]>={customer:['Intelligent grocery shopping','Confirm delivery and COD','Order history','Notifications'],owner:['Merchant inventory and AI intelligence','Store analytics','Agent execution history','Store fulfillment','Notifications'],delivery_partner:['Rider availability','Assigned deliveries','Rider history','Notifications'],admin:['Administration','Store verification','User accounts','Provision account','Delivery incidents','Order dispatch','Notifications']};
export function PortalNav({role}:{role:string}){const {t}=usePortalLocale();return <nav aria-label="Workspace navigation" className="flex flex-wrap gap-2 py-2">{(nav[role]||[]).map(title=><button type="button" key={title} className="rounded-full border border-slate-300 bg-white px-3 py-2 text-xs font-medium hover:bg-teal-50 focus-visible:outline-2 focus-visible:outline-teal-600" onClick={()=>{const el=document.getElementById(sectionId(title));if(el){el.scrollIntoView({block:'start'});el.focus({preventScroll:true})}}}>{t(title)}</button>)}</nav>}
