export interface User {
  id: number;
  email: string;
  full_name: string;
  role: 'approver' | 'analyst';
}

export interface PaginationMeta {
  page: number;
  page_size: number;
  total: number;
}

export interface Vendor {
  id: number;
  name: string;
  email: string | null;
  phone: string | null;
  address: string | null;
  tax_id: string | null;
  status: 'ACTIVE' | 'INACTIVE';
  created_at: string;
  updated_at: string | null;
}

export interface VendorStats {
  invoice_count: number;
  total_billed: string;
  flagged_count: number;
  flagged_rate: number;
  open_discrepancy_value: string;
  last_invoice_date: string | null;
}

export interface POItem {
  id: number;
  line_no: number;
  product_code: string | null;
  description: string;
  unit_of_measure: string;
  ordered_quantity: string;
  unit_price: string;
  line_total: string;
  received_qty: string;
  invoiced_qty: string;
  outstanding_qty: string;
}

export interface PurchaseOrder {
  id: number;
  po_number: string;
  vendor_id: number;
  vendor_name: string | null;
  order_date: string;
  expected_delivery_date: string | null;
  status: string;
  total_amount: string;
  notes: string | null;
  created_at: string;
  items?: POItem[];
}

export interface GoodsReceiptItem {
  id: number;
  grn_id: number;
  po_item_id: number;
  po_id: number;
  received_quantity: string;
  product_description: string | null;
}

export interface GoodsReceipt {
  id: number;
  grn_number: string;
  po_id: number;
  receipt_date: string;
  received_by_user_id: number | null;
  notes: string | null;
  created_at: string;
  items?: GoodsReceiptItem[];
}

export interface Invoice {
  id: number;
  invoice_number: string;
  vendor_id: number;
  vendor_name: string | null;
  po_id: number;
  po_number: string | null;
  invoice_date: string;
  due_date: string | null;
  subtotal: string;
  tax_amount: string;
  total_amount: string;
  status: 'PENDING' | 'MATCHED' | 'FLAGGED' | 'APPROVED' | 'REJECTED';
  notes: string | null;
  created_at: string;
  open_critical_count: number;
  open_warning_count: number;
}

export interface LineComparison {
  invoice_item_id: number;
  po_item_id: number | null;
  ordered_qty: string;
  received_qty_to_date: string;
  prior_invoiced_qty: string;
  invoiced_qty: string;
  allowed_qty: string;
  po_unit_price: string;
  invoice_unit_price: string;
  expected_line_total: string;
  invoice_line_total: string;
  variance_amount: string;
  line_status: string;
  description: string | null;
}

export interface Discrepancy {
  id: number;
  run_id: number;
  invoice_id: number;
  invoice_item_id: number | null;
  po_item_id: number | null;
  kind: string;
  severity: 'CRITICAL' | 'WARNING';
  expected_value: string;
  actual_value: string;
  amount_impact: string;
  message: string;
  related_invoice_id: number | null;
  fingerprint: string;
  resolution_status: 'OPEN' | 'REVIEWED';
  reviewed_by: number | null;
  reviewed_at: string | null;
}

export interface InvoiceDetail {
  invoice: Invoice;
  vendor: Vendor;
  po_summary: {
    id: number;
    po_number: string;
    status: string;
    order_date: string;
    total_amount: string;
  };
  grns: Array<{
    id: number;
    grn_number: string;
    receipt_date: string;
    item_count: number;
    total_received_qty: string;
  }>;
  line_comparison: LineComparison[];
  discrepancies: Discrepancy[];
  approval: {
    id: number;
    decision: string;
    decided_by: number;
    reason: string | null;
    is_override: boolean;
    override_reason: string | null;
    decided_at: string;
  } | null;
  available_actions: string[];
  notes: Array<{
    id: number;
    author_name: string;
    body: string;
    created_at: string;
  }>;
}

export interface ExceptionItem {
  invoice_id: number;
  invoice_number: string;
  vendor_name: string;
  po_number: string;
  invoice_date: string;
  total_amount: string;
  status: string;
  discrepancies: Discrepancy[];
}

export interface DashboardSummary {
  total_invoices: number;
  pending_count: number;
  matched_count: number;
  flagged_count: number;
  approved_count: number;
  rejected_count: number;
  total_invoice_value: string;
  open_discrepancy_value: string;
  outstanding_approvals: number;
}

export interface Conversation {
  id: string;
  user_id: number;
  title: string | null;
  invoice_id: number | null;
  vendor_id: number | null;
  created_at: string;
  updated_at: string;
  message_count: number;
}

export interface StructuredAnswer {
  summary: string;
  verified_facts: Array<{ statement: string; source_call_ids: string[] }>;
  rule_conclusions: Array<{ statement: string; source_call_ids: string[] }>;
  recommendations: string[];
  missing_information: string[];
}

export interface ToolTraceEntry {
  call_id: string;
  tool: string;
  arguments: Record<string, unknown>;
  ok: boolean;
  duration_ms: number;
  error_code: string | null;
}

export interface ConversationMessage {
  id: number;
  role: 'user' | 'assistant';
  content: string;
  structured: StructuredAnswer | null;
  tool_trace: ToolTraceEntry[] | null;
  warnings: string[] | null;
  model: string | null;
  created_at: string;
}
