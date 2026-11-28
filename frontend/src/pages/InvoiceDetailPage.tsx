import React, { useEffect, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { Bot, CheckCircle2, RefreshCw, XCircle } from 'lucide-react';
import api, { extractErrorMessage } from '../api/client';
import { Money } from '../components/Money';
import { StatusBadge } from '../components/StatusBadge';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';
import type { InvoiceDetail } from '../types/api';

export const InvoiceDetailPage: React.FC = () => {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const { user } = useAuth();
  const { pushToast } = useToast();
  const [detail, setDetail] = useState<InvoiceDetail | null>(null);
  const [auditLogs, setAuditLogs] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [noteBody, setNoteBody] = useState('');
  const [rejectReason, setRejectReason] = useState('');
  const [overrideReason, setOverrideReason] = useState('');
  const [showReject, setShowReject] = useState(false);
  const [showOverride, setShowOverride] = useState(false);

  const load = async () => {
    setLoading(true);
    try {
      const [detR, audR] = await Promise.all([
        api.get(`/invoices/${id}`),
        api.get(`/invoices/${id}/audit-logs`),
      ]);
      setDetail(detR.data.data);
      setAuditLogs(audR.data.data);
    } catch (err) {
      pushToast(extractErrorMessage(err), 'error');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, [id]);

  const handleReconcile = async () => {
    try {
      await api.post(`/invoices/${id}/reconcile`);
      pushToast('Reconciliation completed', 'success');
      load();
    } catch (err) {
      pushToast(extractErrorMessage(err), 'error');
    }
  };

  const handleApprove = async (override = false) => {
    try {
      await api.post(`/invoices/${id}/approve`, {
        override,
        override_reason: override ? overrideReason : undefined,
      });
      pushToast('Invoice approved', 'success');
      setShowOverride(false);
      load();
    } catch (err) {
      pushToast(extractErrorMessage(err), 'error');
    }
  };

  const handleReject = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await api.post(`/invoices/${id}/reject`, { reason: rejectReason });
      pushToast('Invoice rejected', 'success');
      setShowReject(false);
      load();
    } catch (err) {
      pushToast(extractErrorMessage(err), 'error');
    }
  };

  const handleReviewDiscrepancy = async (discId: number) => {
    try {
      await api.post(`/exceptions/discrepancies/${discId}/review`, {});
      pushToast('Discrepancy marked as reviewed', 'success');
      load();
    } catch (err) {
      pushToast(extractErrorMessage(err), 'error');
    }
  };

  const handleAddNote = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!noteBody.trim()) return;
    try {
      await api.post(`/invoices/${id}/notes`, { body: noteBody });
      setNoteBody('');
      pushToast('Note added', 'success');
      load();
    } catch (err) {
      pushToast(extractErrorMessage(err), 'error');
    }
  };

  const handleInvestigateAI = async () => {
    if (!detail) return;
    try {
      const resp = await api.post('/assistant/conversations', {
        invoice_id: detail.invoice.id,
        vendor_id: detail.vendor.id,
        title: `Investigate ${detail.invoice.invoice_number}`,
      });
      navigate(`/assistant?conversation=${resp.data.data.id}&invoice=${detail.invoice.id}`);
    } catch (err) {
      pushToast(extractErrorMessage(err), 'error');
    }
  };

  if (loading || !detail) {
    return <div className="py-12 text-center text-slate-500">Loading invoice details...</div>;
  }

  const { invoice, vendor, po_summary, grns, line_comparison, discrepancies, approval, available_actions, notes } = detail;

  return (
    <div className="space-y-6">
      <div className="flex flex-col lg:flex-row lg:items-center lg:justify-between gap-4">
        <div>
          <div className="flex items-center gap-3">
            <h1 className="text-2xl font-bold text-slate-900">{invoice.invoice_number}</h1>
            <StatusBadge status={invoice.status} />
          </div>
          <p className="text-sm text-slate-500 mt-1">
            Vendor: <Link to={`/vendors/${vendor.id}`} className="text-brand-600 hover:underline">{vendor.name}</Link>
            {' · '}PO: <Link to={`/purchase-orders/${po_summary.id}`} className="text-brand-600 hover:underline">{po_summary.po_number}</Link>
            {' · '}Date: {invoice.invoice_date}
          </p>
        </div>

        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            onClick={handleInvestigateAI}
            className="inline-flex items-center gap-2 rounded-lg bg-slate-900 hover:bg-slate-800 text-white px-3.5 py-2 text-sm font-medium"
          >
            <Bot className="h-4 w-4" /> Investigate with AI
          </button>

          {available_actions.includes('RECONCILE') && (
            <button
              type="button"
              onClick={handleReconcile}
              className="inline-flex items-center gap-2 rounded-lg border border-slate-300 bg-white hover:bg-slate-50 px-3.5 py-2 text-sm font-medium"
            >
              <RefreshCw className="h-4 w-4" /> Re-run Match
            </button>
          )}

          {user?.role === 'approver' && available_actions.includes('APPROVE') && (
            <button
              type="button"
              onClick={() => handleApprove(false)}
              className="inline-flex items-center gap-2 rounded-lg bg-emerald-600 hover:bg-emerald-700 text-white px-3.5 py-2 text-sm font-medium"
            >
              <CheckCircle2 className="h-4 w-4" /> Approve
            </button>
          )}

          {user?.role === 'approver' && available_actions.includes('APPROVE_OVERRIDE') && (
            <button
              type="button"
              onClick={() => setShowOverride(true)}
              className="inline-flex items-center gap-2 rounded-lg bg-amber-600 hover:bg-amber-700 text-white px-3.5 py-2 text-sm font-medium"
            >
              <CheckCircle2 className="h-4 w-4" /> Override &amp; Approve
            </button>
          )}

          {user?.role === 'approver' && available_actions.includes('REJECT') && (
            <button
              type="button"
              onClick={() => setShowReject(true)}
              className="inline-flex items-center gap-2 rounded-lg bg-rose-600 hover:bg-rose-700 text-white px-3.5 py-2 text-sm font-medium"
            >
              <XCircle className="h-4 w-4" /> Reject
            </button>
          )}
        </div>
      </div>

      {/* Summary Cards */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <div className="bg-white rounded-xl border border-slate-200 p-4">
          <div className="text-xs font-medium text-slate-500 uppercase">Invoice Amounts</div>
          <div className="mt-2 space-y-1 text-sm">
            <div className="flex justify-between"><span>Subtotal:</span><Money value={invoice.subtotal} /></div>
            <div className="flex justify-between"><span>Tax:</span><Money value={invoice.tax_amount} /></div>
            <div className="flex justify-between font-bold text-slate-900 pt-1 border-t"><span>Total:</span><Money value={invoice.total_amount} /></div>
          </div>
        </div>

        <div className="bg-white rounded-xl border border-slate-200 p-4">
          <div className="text-xs font-medium text-slate-500 uppercase">Purchase Order</div>
          <div className="mt-2 space-y-1 text-sm">
            <div className="flex justify-between"><span>PO Number:</span><span className="font-medium">{po_summary.po_number}</span></div>
            <div className="flex justify-between"><span>PO Status:</span><StatusBadge status={po_summary.status} /></div>
            <div className="flex justify-between"><span>PO Total:</span><Money value={po_summary.total_amount} /></div>
          </div>
        </div>

        <div className="bg-white rounded-xl border border-slate-200 p-4">
          <div className="text-xs font-medium text-slate-500 uppercase">Goods Receipts ({grns.length})</div>
          {grns.length === 0 ? (
            <div className="mt-2 text-sm text-rose-600">No goods receipts recorded yet.</div>
          ) : (
            <div className="mt-2 space-y-1 text-sm">
              {grns.map((g) => (
                <div key={g.id} className="flex justify-between">
                  <Link to={`/goods-receipts/${g.id}`} className="text-brand-600 hover:underline">{g.grn_number}</Link>
                  <span className="text-slate-600">{g.total_received_qty} units ({g.receipt_date})</span>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* Discrepancies */}
      {discrepancies.length > 0 && (
        <div className="bg-white rounded-xl border border-rose-200 p-5 space-y-3">
          <h2 className="text-base font-semibold text-slate-900">
            Reconciliation Discrepancies ({discrepancies.length})
          </h2>
          <div className="space-y-2.5">
            {discrepancies.map((d) => (
              <div key={d.id} className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 rounded-lg border border-slate-200 p-3.5 bg-slate-50">
                <div className="space-y-1">
                  <div className="flex items-center gap-2">
                    <StatusBadge status={d.severity} />
                    <span className="font-semibold text-sm text-slate-900">{d.kind}</span>
                    <StatusBadge status={d.resolution_status} />
                  </div>
                  <p className="text-sm text-slate-700">{d.message}</p>
                  <div className="text-xs text-slate-500">
                    Impact: <Money value={d.amount_impact} className="font-semibold text-rose-700" />
                  </div>
                </div>
                {d.resolution_status === 'OPEN' && (
                  <button
                    type="button"
                    onClick={() => handleReviewDiscrepancy(d.id)}
                    className="shrink-0 rounded-lg border border-slate-300 bg-white hover:bg-slate-100 px-3 py-1.5 text-xs font-medium"
                  >
                    Mark Reviewed
                  </button>
                )}
              </div>
            ))}
          </div>
        </div>
      )}

      {/* 3-Way Line Comparison */}
      <div className="bg-white rounded-xl border border-slate-200 overflow-hidden">
        <div className="px-5 py-4 border-b border-slate-200">
          <h2 className="text-base font-semibold text-slate-900">Three-Way Line-Item Comparison</h2>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-sm text-left">
            <thead className="bg-slate-50 text-slate-600 border-b border-slate-200">
              <tr>
                <th className="px-4 py-3">Item</th>
                <th className="px-4 py-3 text-right">Ordered</th>
                <th className="px-4 py-3 text-right">Received</th>
                <th className="px-4 py-3 text-right">Invoiced</th>
                <th className="px-4 py-3 text-right">PO Price</th>
                <th className="px-4 py-3 text-right">Inv Price</th>
                <th className="px-4 py-3 text-right">Variance</th>
                <th className="px-4 py-3">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {line_comparison.map((lc) => (
                <tr key={lc.invoice_item_id}>
                  <td className="px-4 py-3 font-medium">{lc.description || `Item #${lc.invoice_item_id}`}</td>
                  <td className="px-4 py-3 text-right tabular-nums">{lc.ordered_qty}</td>
                  <td className="px-4 py-3 text-right tabular-nums">{lc.received_qty_to_date}</td>
                  <td className="px-4 py-3 text-right tabular-nums">{lc.invoiced_qty}</td>
                  <td className="px-4 py-3 text-right"><Money value={lc.po_unit_price} /></td>
                  <td className="px-4 py-3 text-right"><Money value={lc.invoice_unit_price} /></td>
                  <td className="px-4 py-3 text-right font-medium text-rose-600"><Money value={lc.variance_amount} /></td>
                  <td className="px-4 py-3"><StatusBadge status={lc.line_status} /></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Approval / Notes / Audit */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-white rounded-xl border border-slate-200 p-5 space-y-4">
          <h2 className="text-base font-semibold text-slate-900">Investigation Notes</h2>
          {approval && (
            <div className="rounded-lg bg-slate-50 border border-slate-200 p-3 text-sm">
              <div className="font-semibold">Decision: {approval.decision}</div>
              {approval.reason && <div className="text-slate-600 mt-1">Reason: {approval.reason}</div>}
              {approval.override_reason && <div className="text-amber-700 mt-1">Override: {approval.override_reason}</div>}
            </div>
          )}
          <div className="space-y-2 max-h-60 overflow-y-auto">
            {notes.length === 0 ? (
              <div className="text-sm text-slate-400">No notes added yet.</div>
            ) : (
              notes.map((n) => (
                <div key={n.id} className="rounded-lg border border-slate-100 bg-slate-50 p-3 text-sm">
                  <div className="flex justify-between text-xs text-slate-500 mb-1">
                    <span className="font-medium text-slate-700">{n.author_name}</span>
                    <span>{new Date(n.created_at).toLocaleString()}</span>
                  </div>
                  <p className="text-slate-800">{n.body}</p>
                </div>
              ))
            )}
          </div>
          <form onSubmit={handleAddNote} className="flex gap-2">
            <input
              value={noteBody}
              onChange={(e) => setNoteBody(e.target.value)}
              placeholder="Add investigation note..."
              className="flex-1 rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
            <button type="submit" className="rounded-lg bg-brand-600 text-white px-4 py-2 text-sm font-medium">
              Add
            </button>
          </form>
        </div>

        <div className="bg-white rounded-xl border border-slate-200 p-5 space-y-4">
          <h2 className="text-base font-semibold text-slate-900">Audit Timeline</h2>
          <div className="space-y-2 max-h-72 overflow-y-auto">
            {auditLogs.map((a) => (
              <div key={a.id} className="flex items-start justify-between text-xs border-b border-slate-100 pb-2">
                <div>
                  <span className="font-semibold text-slate-800">{a.action}</span>
                  <span className="text-slate-500 ml-2">({a.actor_type})</span>
                </div>
                <span className="text-slate-400">{new Date(a.created_at).toLocaleString()}</span>
              </div>
            ))}
          </div>
        </div>
      </div>

      {showReject && (
        <div className="fixed inset-0 z-50 bg-black/50 flex items-center justify-center p-4">
          <form onSubmit={handleReject} className="bg-white rounded-xl max-w-md w-full p-6 space-y-4">
            <h3 className="text-lg font-bold">Reject Invoice</h3>
            <textarea
              required
              minLength={10}
              value={rejectReason}
              onChange={(e) => setRejectReason(e.target.value)}
              placeholder="Mandatory rejection reason (min 10 characters)..."
              className="w-full rounded-lg border border-slate-300 p-3 text-sm h-28"
            />
            <div className="flex justify-end gap-2">
              <button type="button" onClick={() => setShowReject(false)} className="px-4 py-2 rounded-lg border text-sm">
                Cancel
              </button>
              <button type="submit" className="px-4 py-2 rounded-lg bg-rose-600 text-white text-sm font-medium">
                Confirm Reject
              </button>
            </div>
          </form>
        </div>
      )}

      {showOverride && (
        <div className="fixed inset-0 z-50 bg-black/50 flex items-center justify-center p-4">
          <div className="bg-white rounded-xl max-w-md w-full p-6 space-y-4">
            <h3 className="text-lg font-bold">Audited Override Approval</h3>
            <p className="text-xs text-slate-600">
              This invoice has open CRITICAL discrepancies. Provide an audited override reason (min 20 characters).
            </p>
            <textarea
              value={overrideReason}
              onChange={(e) => setOverrideReason(e.target.value)}
              placeholder="Override justification..."
              className="w-full rounded-lg border border-slate-300 p-3 text-sm h-28"
            />
            <div className="flex justify-end gap-2">
              <button type="button" onClick={() => setShowOverride(false)} className="px-4 py-2 rounded-lg border text-sm">
                Cancel
              </button>
              <button
                type="button"
                onClick={() => handleApprove(true)}
                className="px-4 py-2 rounded-lg bg-amber-600 text-white text-sm font-medium"
              >
                Confirm Override Approve
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
