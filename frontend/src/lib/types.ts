export type UserRole = 'ADMIN' | 'MANAGER' | 'REQUESTER' | 'VIEWER';
export type PurchaseRequestSource = 'MCP_CLAUDE' | 'WEB_UI';
export type PurchaseRequestStatus =
  | 'DRAFT'
  | 'PENDING_APPROVAL'
  | 'APPROVED'
  | 'REJECTED'
  | 'CANCELLED';
export type PurchaseOrderStatus = 'ISSUED' | 'CANCELLED';

export interface User {
  id: string;
  email: string;
  full_name: string;
  role: UserRole;
  department_id: string | null;
  is_active: boolean;
  created_at: string;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
  expires_in: number;
  user: User;
}

export interface HealthResponse {
  status: string;
  service: string;
  environment: string;
  database_connected: boolean;
  default_currency: string;
}

export interface Department {
  id: string;
  code: string;
  name: string;
  currency: string;
  total_budget_minor: number;
  spent_budget_minor: number;
  available_budget_minor: number;
  total_budget: string;
  spent_budget: string;
  available_budget: string;
  utilization_percent: number;
  fiscal_period: string;
  created_at: string;
  updated_at: string;
}

export interface QuoteLineItem {
  id: string;
  description: string;
  quantity: string;
  unit_price_minor: number;
  line_total_minor: number;
  unit_price: string;
  line_total: string;
}

export interface QuoteLineItemInput {
  description: string;
  quantity: string;
  unit_price: string;
}

export interface VendorQuote {
  id: string;
  purchase_request_id: string;
  vendor_name: string;
  vendor_email: string | null;
  vendor_address: string | null;
  quote_reference: string | null;
  currency: string;
  subtotal_minor: number;
  tax_minor: number;
  total_minor: number;
  subtotal: string;
  tax: string;
  total: string;
  delivery_days: number | null;
  payment_terms: string | null;
  warranty_terms: string | null;
  notes: string | null;
  is_recommended_externally: boolean;
  line_items: QuoteLineItem[];
  created_at: string;
  updated_at: string;
}

export interface VendorQuoteCreateInput {
  vendor_name: string;
  vendor_email?: string | null;
  vendor_address?: string | null;
  quote_reference?: string | null;
  currency?: string;
  subtotal?: string | null;
  tax: string;
  delivery_days?: number | null;
  payment_terms?: string | null;
  warranty_terms?: string | null;
  notes?: string | null;
  is_recommended_externally?: boolean;
  line_items?: QuoteLineItemInput[];
}

export interface BudgetCheck {
  department_code: string;
  currency: string;
  requested_amount_minor: number;
  available_budget_minor: number;
  requested_amount: string;
  available_budget: string;
  sufficient: boolean;
  shortfall_minor: number;
  shortfall: string;
  remaining_after_purchase_minor: number;
  remaining_after_purchase: string;
}

export interface PurchaseOrderSummary {
  id: string;
  po_number: string;
  vendor_name: string;
  currency: string;
  subtotal_minor: number;
  tax_minor: number;
  total_minor: number;
  subtotal: string;
  tax: string;
  total: string;
  status: PurchaseOrderStatus;
  issued_at: string;
}

export interface PurchaseRequestSummary {
  id: string;
  request_number: string;
  title: string;
  category: string;
  department_id: string;
  department_code: string;
  department_name: string;
  requester_id: string | null;
  requester_name: string | null;
  source: PurchaseRequestSource;
  status: PurchaseRequestStatus;
  currency: string;
  estimated_amount_minor: number;
  estimated_amount: string;
  approved_amount_minor: number | null;
  approved_amount: string | null;
  selected_quote_id: string | null;
  quote_count: number;
  lowest_quote_minor: number | null;
  lowest_quote: string | null;
  po_number: string | null;
  created_at: string;
  updated_at: string;
}

export interface PurchaseRequestDetail {
  id: string;
  request_number: string;
  title: string;
  description: string | null;
  category: string;
  department_id: string;
  department_code: string;
  department_name: string;
  requester_id: string | null;
  requester_name: string | null;
  source: PurchaseRequestSource;
  status: PurchaseRequestStatus;
  currency: string;
  estimated_amount_minor: number;
  estimated_amount: string;
  selected_quote_id: string | null;
  approved_amount_minor: number | null;
  approved_amount: string | null;
  approved_by_name: string | null;
  approved_at: string | null;
  rejected_by_name: string | null;
  rejected_at: string | null;
  rejection_reason: string | null;
  recommendation_notes: string | null;
  quotes: VendorQuote[];
  budget_check: BudgetCheck;
  purchase_order: PurchaseOrderSummary | null;
  created_at: string;
  updated_at: string;
}

export interface PurchaseOrder {
  id: string;
  po_number: string;
  purchase_request_id: string;
  request_number: string;
  request_title: string;
  vendor_quote_id: string;
  department_id: string;
  department_code: string;
  department_name: string;
  vendor_name: string;
  vendor_email: string | null;
  vendor_address: string | null;
  currency: string;
  subtotal_minor: number;
  tax_minor: number;
  total_minor: number;
  subtotal: string;
  tax: string;
  total: string;
  status: PurchaseOrderStatus;
  issued_by_id: string;
  issued_by_name: string;
  issued_at: string;
  line_items: QuoteLineItem[];
}

export interface AuditLog {
  id: string;
  entity_type: string;
  entity_id: string;
  action: string;
  actor_type: 'USER' | 'MCP_CLIENT' | 'SYSTEM';
  actor_id: string | null;
  actor_label: string;
  details_json: Record<string, unknown>;
  created_at: string;
}

export interface DashboardSummary {
  currency: string;
  total_budget_minor: number;
  total_spent_minor: number;
  total_available_minor: number;
  total_budget: string;
  total_spent: string;
  total_available: string;
  overall_utilization_percent: number;
  total_requests: number;
  pending_approvals: number;
  approved_requests: number;
  rejected_requests: number;
  draft_requests: number;
  total_purchase_orders: number;
  mcp_created_requests: number;
  departments: Department[];
  recent_audit_logs: AuditLog[];
}

export interface McpInfo {
  server_name: string;
  endpoint: string;
  mount_path: string;
  transport: string;
  stateless_http: boolean;
  json_response: boolean;
  auth: {
    mode: string;
    header: string;
    configured: boolean;
    oauth_note: string;
  };
  tools: string[];
  security_guardrails: string[];
  instructions: string;
}
