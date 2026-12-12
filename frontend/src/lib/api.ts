import type {
  AuditLog,
  DashboardSummary,
  Department,
  HealthResponse,
  McpInfo,
  PurchaseOrder,
  PurchaseRequestDetail,
  PurchaseRequestSummary,
  TokenResponse,
  User,
  VendorQuote,
  VendorQuoteCreateInput,
} from './types';

export const API_BASE_URL = (
  import.meta.env.VITE_API_BASE_URL || 'https://spendpilot-api.onrender.com'
).replace(/\/+$/, '');

const TOKEN_STORAGE_KEY = 'spendpilot_access_token';

export function getStoredToken(): string | null {
  try {
    return localStorage.getItem(TOKEN_STORAGE_KEY);
  } catch {
    return null;
  }
}

export function setStoredToken(token: string | null): void {
  try {
    if (token) {
      localStorage.setItem(TOKEN_STORAGE_KEY, token);
    } else {
      localStorage.removeItem(TOKEN_STORAGE_KEY);
    }
  } catch {
    // ignore storage errors
  }
}

export class ApiError extends Error {
  status: number;
  code: string;
  details: Record<string, unknown>;

  constructor(
    message: string,
    status: number,
    code: string = 'API_ERROR',
    details: Record<string, unknown> = {},
  ) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.code = code;
    this.details = details;
  }
}

type UnauthorizedHandler = () => void;
let onUnauthorized: UnauthorizedHandler | null = null;
export function registerUnauthorizedHandler(handler: UnauthorizedHandler | null) {
  onUnauthorized = handler;
}

async function request<T>(
  path: string,
  options: RequestInit & { skipAuth?: boolean } = {},
): Promise<T> {
  const { skipAuth, headers: customHeaders, ...rest } = options;
  const headers = new Headers(customHeaders);

  if (!headers.has('Content-Type') && rest.body && typeof rest.body === 'string') {
    headers.set('Content-Type', 'application/json');
  }

  if (!skipAuth) {
    const token = getStoredToken();
    if (token) {
      headers.set('Authorization', `Bearer ${token}`);
    }
  }

  let response: Response;
  try {
    response = await fetch(`${API_BASE_URL}${path}`, { ...rest, headers });
  } catch {
    throw new ApiError(
      'Unable to reach the SpendPilot API. If the Render free instance is waking up, please retry in a moment.',
      0,
      'NETWORK_ERROR',
    );
  }

  if (!response.ok) {
    let message = `Request failed (${response.status})`;
    let code = 'API_ERROR';
    let details: Record<string, unknown> = {};

    try {
      const data = await response.json();
      if (data?.error?.message) {
        message = String(data.error.message);
        code = String(data.error.code || code);
        details = (data.error.details as Record<string, unknown>) || {};
      } else if (data?.detail) {
        message = typeof data.detail === 'string' ? data.detail : JSON.stringify(data.detail);
      }
    } catch {
      // ignore non-JSON error body
    }

    if (response.status === 401 && !skipAuth && onUnauthorized) {
      onUnauthorized();
    }

    throw new ApiError(message, response.status, code, details);
  }

  if (response.status === 204) {
    return undefined as T;
  }

  return (await response.json()) as T;
}

export const api = {
  // Public
  health: () => request<HealthResponse>('/api/v1/health', { skipAuth: true }),

  // Auth
  login: (email: string, password: string) =>
    request<TokenResponse>('/api/v1/auth/login', {
      method: 'POST',
      skipAuth: true,
      body: JSON.stringify({ email, password }),
    }),
  me: () => request<User>('/api/v1/auth/me'),

  // Dashboard
  dashboardSummary: () => request<DashboardSummary>('/api/v1/dashboard/summary'),

  // Departments
  listDepartments: () => request<Department[]>('/api/v1/departments'),
  createDepartment: (payload: {
    code: string;
    name: string;
    currency: string;
    total_budget: string;
    fiscal_period: string;
  }) =>
    request<Department>('/api/v1/departments', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  updateDepartment: (
    id: string,
    payload: { name?: string; total_budget?: string; fiscal_period?: string },
  ) =>
    request<Department>(`/api/v1/departments/${id}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),

  // Purchase Requests
  listPurchaseRequests: (params?: {
    status?: string;
    department_id?: string;
    source?: string;
    q?: string;
    limit?: number;
  }) => {
    const sp = new URLSearchParams();
    if (params?.status) sp.set('status', params.status);
    if (params?.department_id) sp.set('department_id', params.department_id);
    if (params?.source) sp.set('source', params.source);
    if (params?.q) sp.set('q', params.q);
    if (params?.limit) sp.set('limit', String(params.limit));
    const qs = sp.toString();
    return request<PurchaseRequestSummary[]>(`/api/v1/purchase-requests${qs ? `?${qs}` : ''}`);
  },
  getPurchaseRequest: (id: string) =>
    request<PurchaseRequestDetail>(`/api/v1/purchase-requests/${id}`),
  createPurchaseRequest: (payload: {
    title: string;
    description?: string | null;
    category: string;
    department_id: string;
    currency?: string;
    estimated_amount?: string;
    recommendation_notes?: string | null;
    quotes?: VendorQuoteCreateInput[];
  }) =>
    request<PurchaseRequestDetail>('/api/v1/purchase-requests', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  updatePurchaseRequest: (
    id: string,
    payload: {
      title?: string;
      description?: string | null;
      category?: string;
      department_id?: string;
      estimated_amount?: string;
      selected_quote_id?: string | null;
      recommendation_notes?: string | null;
    },
  ) =>
    request<PurchaseRequestDetail>(`/api/v1/purchase-requests/${id}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),
  submitPurchaseRequest: (id: string) =>
    request<PurchaseRequestDetail>(`/api/v1/purchase-requests/${id}/submit`, {
      method: 'POST',
    }),
  approvePurchaseRequest: (id: string, selectedQuoteId?: string) =>
    request<PurchaseRequestDetail>(`/api/v1/purchase-requests/${id}/approve`, {
      method: 'POST',
      body: JSON.stringify(
        selectedQuoteId ? { selected_quote_id: selectedQuoteId } : {},
      ),
    }),
  rejectPurchaseRequest: (id: string, rejectionReason: string) =>
    request<PurchaseRequestDetail>(`/api/v1/purchase-requests/${id}/reject`, {
      method: 'POST',
      body: JSON.stringify({ rejection_reason: rejectionReason }),
    }),

  // Quotes
  addQuote: (prId: string, payload: VendorQuoteCreateInput) =>
    request<VendorQuote>(`/api/v1/purchase-requests/${prId}/quotes`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  updateQuote: (quoteId: string, payload: Partial<VendorQuoteCreateInput>) =>
    request<VendorQuote>(`/api/v1/quotes/${quoteId}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),

  // Purchase Orders
  listPurchaseOrders: () => request<PurchaseOrder[]>('/api/v1/purchase-orders'),
  getPurchaseOrder: (id: string) => request<PurchaseOrder>(`/api/v1/purchase-orders/${id}`),
  downloadPurchaseOrderPdf: async (poId: string, poNumber: string): Promise<void> => {
    const token = getStoredToken();
    const headers = new Headers();
    if (token) headers.set('Authorization', `Bearer ${token}`);
    const response = await fetch(`${API_BASE_URL}/api/v1/purchase-orders/${poId}/pdf`, {
      headers,
    });
    if (!response.ok) {
      if (response.status === 401 && onUnauthorized) onUnauthorized();
      throw new ApiError(`Failed to download PDF (${response.status})`, response.status);
    }
    const blob = await response.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `${poNumber}.pdf`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
  },

  // Audit Logs
  listAuditLogs: (params?: {
    entity_type?: string;
    entity_id?: string;
    action?: string;
    limit?: number;
  }) => {
    const sp = new URLSearchParams();
    if (params?.entity_type) sp.set('entity_type', params.entity_type);
    if (params?.entity_id) sp.set('entity_id', params.entity_id);
    if (params?.action) sp.set('action', params.action);
    if (params?.limit) sp.set('limit', String(params.limit));
    const qs = sp.toString();
    return request<AuditLog[]>(`/api/v1/audit-logs${qs ? `?${qs}` : ''}`);
  },

  // MCP Info
  getMcpInfo: () => request<McpInfo>('/api/v1/mcp-info'),
};
