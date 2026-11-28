import {usePortalLocale} from './PortalLocale';
import React from 'react';
import { WifiOff } from 'lucide-react';
import { useOnlineStatus } from '../hooks/useOnlineStatus';

export const OfflineIndicator: React.FC<{live?:boolean}> = ({live=false}) => {
  const {t}=usePortalLocale();
  const isOnline = useOnlineStatus();
  if (isOnline) return null;

  return (
    <div className="fixed bottom-4 left-4 z-50 flex items-center gap-2 rounded-lg border border-amber-300 bg-amber-50 px-3 py-2 text-xs font-medium text-amber-900">
      <WifiOff className="h-3.5 w-3.5 text-amber-700" />
      {t(live?'Offline — live stock and order operations require connectivity.':'Offline Mode — Cached preview data may be stale.')}
    </div>
  );
};
