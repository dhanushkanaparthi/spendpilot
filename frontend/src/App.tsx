import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { AuthProvider } from '@/hooks/useAuth';
import { ToastProvider } from '@/hooks/useToast';
import { ProtectedRoute } from '@/components/ProtectedRoute';
import { AppLayout } from '@/components/AppLayout';
import { LoginPage } from '@/pages/LoginPage';
import { DashboardPage } from '@/pages/DashboardPage';
import { DepartmentsPage } from '@/pages/DepartmentsPage';
import { PurchaseRequestsPage } from '@/pages/PurchaseRequestsPage';
import { PurchaseRequestDetailPage } from '@/pages/PurchaseRequestDetailPage';
import { ApprovalCenterPage } from '@/pages/ApprovalCenterPage';
import { PurchaseOrdersPage } from '@/pages/PurchaseOrdersPage';
import { AuditLogsPage } from '@/pages/AuditLogsPage';
import { McpIntegrationPage } from '@/pages/McpIntegrationPage';

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 15_000,
      refetchOnWindowFocus: false,
      retry: 1, // Safe read-only retries only (helps Render cold starts)
    },
    mutations: {
      retry: false, // Never auto-retry non-idempotent write operations
    },
  },
});

export default function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <AuthProvider>
        <ToastProvider>
          <BrowserRouter>
            <Routes>
              <Route path="/login" element={<LoginPage />} />
              <Route
                element={
                  <ProtectedRoute>
                    <AppLayout />
                  </ProtectedRoute>
                }
              >
                <Route path="/" element={<DashboardPage />} />
                <Route path="/departments" element={<DepartmentsPage />} />
                <Route path="/purchase-requests" element={<PurchaseRequestsPage />} />
                <Route path="/purchase-requests/:id" element={<PurchaseRequestDetailPage />} />
                <Route path="/approvals" element={<ApprovalCenterPage />} />
                <Route path="/purchase-orders" element={<PurchaseOrdersPage />} />
                <Route path="/audit-logs" element={<AuditLogsPage />} />
                <Route path="/mcp" element={<McpIntegrationPage />} />
              </Route>
              <Route path="*" element={<Navigate to="/" replace />} />
            </Routes>
          </BrowserRouter>
        </ToastProvider>
      </AuthProvider>
    </QueryClientProvider>
  );
}
