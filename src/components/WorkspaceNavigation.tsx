import {createContext, useContext, type ReactNode} from 'react';
import {Tr, usePortalLocale} from './PortalLocale';
import {Bell, ChartNoAxesColumn, ClipboardList, House, LayoutGrid, Package, Settings, ShoppingBasket, Sparkles, Store, Truck, UserCheck, Users} from 'lucide-react';

export const WorkspacePage = createContext({page:'Shop', go:(_page:string)=>{}});

const icons={Overview:House,Shop:Store,Orders:ClipboardList,Products:Package,Inventory:LayoutGrid,Analytics:ChartNoAxesColumn,
  'Business Advisor':Sparkles,'Store settings':Settings,Notifications:Bell,Approvals:UserCheck,Users,Stores:Store,
  'Delivery operations':Truck,'AI monitoring':Sparkles,'Current delivery':Truck,Availability:Settings,History:ClipboardList,
  'Smart Shopping':Sparkles,Cart:ShoppingBasket,'Lists & recommendations':ClipboardList};
export function WorkspaceNav({pages,layout='horizontal'}:{pages:readonly string[];layout?:'horizontal'|'workspace'|'rider'}) {
  const {page,go}=useContext(WorkspacePage);
  const {t}=usePortalLocale();
  const navClass=layout==='workspace'
    ?'flex gap-1 overflow-x-auto lg:sticky lg:top-[78px] lg:flex-col lg:rounded-2xl lg:bg-white lg:p-3'
    :layout==='rider'?'flex justify-between gap-1 rounded-xl bg-white px-2 py-1 shadow-sm'
    :'flex gap-1 overflow-x-auto border-b border-slate-200';
  return <nav aria-label={t('Workspace navigation')} className={navClass}>
    {pages.map(label=>{
      const Icon=icons[label as keyof typeof icons]||LayoutGrid;
      return <button key={label} type="button" aria-current={label===page?'page':undefined} onClick={()=>go(label)}
        className={`flex shrink-0 items-center gap-2 rounded-lg px-3 py-2.5 text-sm font-semibold ${layout==='rider'?'flex-col !gap-1 !px-2 text-xs':''} ${label===page?'bg-emerald-100 text-emerald-950':'text-slate-600 hover:bg-slate-100'}`}>
        <Icon size={17} aria-hidden="true"/><Tr>{label}</Tr>
      </button>;
    })}
  </nav>;
}

export function WorkspacePanel({pages,children}:{pages:readonly string[];children:ReactNode}) {
  const {page}=useContext(WorkspacePage);
  if(!pages.includes(page))return null;
  return <div className="min-w-0 space-y-4">{children}</div>;
}
