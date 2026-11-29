import { lazy, Suspense } from 'react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { StoreProvider } from './hooks/useStoreContext';
import { DashboardLayout } from './layouts/DashboardLayout';

const LivePortal = lazy(() => import('./routes/LivePortal').then(({ LivePortal }) => ({ default: LivePortal })));
const StoreDashboardPage = lazy(() => import('./routes/StoreDashboardPage').then(({ StoreDashboardPage }) => ({ default: StoreDashboardPage })));
const LoginPage = lazy(() => import('./routes/LoginPage').then(({ LoginPage }) => ({ default: LoginPage })));
const ProductCataloguePage = lazy(() => import('./routes/ProductCataloguePage').then(({ ProductCataloguePage }) => ({ default: ProductCataloguePage })));
const InventoryManagementPage = lazy(() => import('./routes/InventoryManagementPage').then(({ InventoryManagementPage }) => ({ default: InventoryManagementPage })));
const SettingsPage = lazy(() => import('./routes/SettingsPage').then(({ SettingsPage }) => ({ default: SettingsPage })));
const AgentRunsPage = lazy(() => import('./routes/AgentRunsPage').then(({ AgentRunsPage }) => ({ default: AgentRunsPage })));
const DemandForecastingPage = lazy(() => import('./routes/StagePreviewPages').then(({ DemandForecastingPage }) => ({ default: DemandForecastingPage })));
const DetectionReviewPage = lazy(() => import('./routes/StagePreviewPages').then(({ DetectionReviewPage }) => ({ default: DetectionReviewPage })));
const PricingInboxPage = lazy(() => import('./routes/StagePreviewPages').then(({ PricingInboxPage }) => ({ default: PricingInboxPage })));
const ProductAnalyticsPage = lazy(() => import('./routes/StagePreviewPages').then(({ ProductAnalyticsPage }) => ({ default: ProductAnalyticsPage })));
const ReferenceImagesPage = lazy(() => import('./routes/StagePreviewPages').then(({ ReferenceImagesPage }) => ({ default: ReferenceImagesPage })));
const ReorderRecommendationsPage = lazy(() => import('./routes/StagePreviewPages').then(({ ReorderRecommendationsPage }) => ({ default: ReorderRecommendationsPage })));
const SmartPricingDashboardPage = lazy(() => import('./routes/StagePreviewPages').then(({ SmartPricingDashboardPage }) => ({ default: SmartPricingDashboardPage })));
const UploadShelfPhotoPage = lazy(() => import('./routes/StagePreviewPages').then(({ UploadShelfPhotoPage }) => ({ default: UploadShelfPhotoPage })));

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 30_000,
      retry: 1,
    },
  },
});

export default function App() {
  const liveOnly=import.meta.env.VITE_LIVE_ONLY==='true';
  if(liveOnly)return <QueryClientProvider client={queryClient}><BrowserRouter><Suspense fallback={<div role="status" className="p-6 text-sm text-slate-600">Loading workspace…</div>}><Routes><Route path="/" element={<LivePortal/>}/><Route path="/live" element={<LivePortal/>}/><Route path="*" element={<Navigate to="/" replace/>}/></Routes></Suspense></BrowserRouter></QueryClientProvider>;
  return (
    <QueryClientProvider client={queryClient}>
        <BrowserRouter>
          <Suspense fallback={<div role="status" className="p-6 text-sm text-slate-600">Loading workspace…</div>}><Routes>
            <Route path="/" element={<LivePortal />} />
            <Route path="/live" element={<LivePortal />} />
            <Route element={<StoreProvider><DashboardLayout /></StoreProvider>}>
              <Route path="/preview" element={<StoreDashboardPage />} />
              <Route path="/login" element={<LoginPage />} />
              <Route path="/catalogue" element={<ProductCataloguePage />} />
              <Route path="/inventory" element={<InventoryManagementPage />} />
              <Route path="/upload-photo" element={<UploadShelfPhotoPage />} />
              <Route path="/detection-review" element={<DetectionReviewPage />} />
              <Route path="/reference-images" element={<ReferenceImagesPage />} />
              <Route path="/forecasting" element={<DemandForecastingPage />} />
              <Route path="/reorders" element={<ReorderRecommendationsPage />} />
              <Route path="/pricing" element={<SmartPricingDashboardPage />} />
              <Route path="/pricing-inbox" element={<PricingInboxPage />} />
              <Route path="/analytics" element={<ProductAnalyticsPage />} />
              <Route path="/agent-runs" element={<AgentRunsPage />} />
              <Route path="/settings" element={<SettingsPage />} />
              <Route path="*" element={<Navigate to="/" replace />} />
            </Route>
          </Routes></Suspense>
        </BrowserRouter>
    </QueryClientProvider>
  );
}
